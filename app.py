from flask import Flask, render_template, request, redirect, url_for, flash
from config import DevelopmentConfig
from models import db, Cliente, Pizza, Pedido, DetallePedido
import forms
from sqlalchemy import func
import datetime

app = Flask(__name__)
app.config.from_object(DevelopmentConfig)
db.init_app(app)

# Lista temporal para almacenar el pedido en curso
detalles_temporal = []

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12
}

DIAS = {
    "lunes": "Monday", "martes": "Tuesday", "miercoles": "Wednesday", 
    "jueves": "Thursday", "viernes": "Friday", "sabado": "Saturday", "domingo": "Sunday"
}

@app.route("/", methods=['GET', 'POST'])
def index():
    global detalles_temporal
    form = forms.PizzaForm(request.form)
    
    # Datos para el panel lateral de ventas del día
    hoy = datetime.date.today()
    ventas_hoy = db.session.query(
        Cliente.nombre, 
        func.sum(Pedido.total).label('total_cliente')
    ).join(Pedido).filter(Pedido.fecha == hoy).group_by(Cliente.nombre).all()
    total_dia = db.session.query(func.sum(Pedido.total)).filter(Pedido.fecha == hoy).scalar() or 0

    if request.method == 'POST':
        # ACCIÓN: AGREGAR PIZZA A LA LISTA TEMPORAL
        if 'agregar' in request.form:
            if form.validate():
                precio_base = int(form.tamano.data)
                costo_ingredientes = len(form.ingredientes.data) * 10
                subtotal = (precio_base + costo_ingredientes) * form.num_pizzas.data
                
                detalles_temporal.append({
                    'id_temp': len(detalles_temporal) + 1,
                    'nombre': form.nombre.data,
                    'direccion': form.direccion.data,
                    'telefono': form.telefono.data,
                    'fecha': form.fecha_pedido.data,
                    'tamano': dict(form.tamano.choices).get(form.tamano.data),
                    'ingredientes': ", ".join([dict(form.ingredientes.choices).get(i) for i in form.ingredientes.data]),
                    'num_pizzas': form.num_pizzas.data,
                    'subtotal': subtotal,
                    'raw_tamano': form.tamano.data, # Importante para la función 'cargar'
                    'raw_ingredientes': ",".join(form.ingredientes.data) # Importante para la función 'cargar'
                })
                flash("Pizza agregada a la lista.")
                return redirect(url_for('index'))

        # ACCIÓN: GUARDAR PEDIDO EN BASE DE DATOS
        elif 'terminar' in request.form:
            if not detalles_temporal:
                flash("Error: Agregue al menos una pizza antes de terminar.")
                return redirect(url_for('index'))
            
            if not form.nombre.data or not form.fecha_pedido.data:
                flash("Error: Nombre y Fecha son obligatorios para finalizar el pedido.")
                return render_template("index.html", form=form, detalles=detalles_temporal, ventas_hoy=ventas_hoy, total_dia=total_dia)

            try:
                gran_total = sum(p['subtotal'] for p in detalles_temporal)
                
                # 1. Guardar Cliente
                cliente = Cliente(nombre=form.nombre.data, direccion=form.direccion.data, telefono=form.telefono.data)
                db.session.add(cliente)
                db.session.flush()

                # 2. Guardar Pedido
                pedido = Pedido(id_cliente=cliente.id_cliente, fecha=form.fecha_pedido.data, total=gran_total)
                db.session.add(pedido)
                db.session.flush()

                # 3. Guardar Pizzas y Detalles
                for p in detalles_temporal:
                    piz = Pizza(tamano=p['tamano'], ingredientes=p['ingredientes'], precio=p['subtotal']/p['num_pizzas'])
                    db.session.add(piz)
                    db.session.flush()
                    
                    det = DetallePedido(id_pedido=pedido.id_pedido, id_pizza=piz.id_pizza, cantidad=p['num_pizzas'], subtotal=p['subtotal'])
                    db.session.add(det)

                db.session.commit()
                flash(f"¡Pedido Terminado con éxito! Total a pagar: ${gran_total}")
                detalles_temporal = [] # Limpiar lista
                return redirect(url_for('index'))
            except Exception as e:
                db.session.rollback()
                flash(f"Error en la base de datos: {str(e)}")

    return render_template("index.html", form=form, detalles=detalles_temporal, ventas_hoy=ventas_hoy, total_dia=total_dia)

@app.route("/quitar/<int:id_temp>")
def quitar(id_temp):
    global detalles_temporal
    detalles_temporal = [p for p in detalles_temporal if p['id_temp'] != id_temp]
    return redirect(url_for('index'))

@app.route("/cargar/<int:id_temp>")
def cargar(id_temp):
    global detalles_temporal
    p_sel = next((p for p in detalles_temporal if p['id_temp'] == id_temp), None)
    
    if p_sel:
        # Re-inicializamos el formulario con TODOS los datos, incluyendo Radio y Checkboxes
        form_llenado = forms.PizzaForm(
            nombre=p_sel['nombre'],
            direccion=p_sel['direccion'],
            telefono=p_sel['telefono'],
            fecha_pedido=p_sel['fecha'],
            tamano=p_sel['raw_tamano'], # Carga el RadioButton
            ingredientes=p_sel['raw_ingredientes'].split(','), # Convierte string a lista para Checkboxes
            num_pizzas=p_sel['num_pizzas']
        )
        
        # Recalcular ventas del día para el renderizado
        hoy = datetime.date.today()
        ventas_hoy = db.session.query(Cliente.nombre, func.sum(Pedido.total).label('total_cliente')).join(Pedido).filter(Pedido.fecha == hoy).group_by(Cliente.nombre).all()
        total_dia = db.session.query(func.sum(Pedido.total)).filter(Pedido.fecha == hoy).scalar() or 0
        
        return render_template("index.html", form=form_llenado, detalles=detalles_temporal, ventas_hoy=ventas_hoy, total_dia=total_dia)
    
    return redirect(url_for('index'))

@app.route("/consultas", methods=['GET', 'POST'])
def consultas():
    resultados, total, busqueda, tipo = [], 0, "", ""
    if request.method == 'POST':
        valor = request.form.get('valor').lower()
        if valor in MESES:
            tipo, busqueda, num = "Mes", valor.capitalize(), MESES.get(valor)
            resultados = db.session.query(Pedido.fecha, Cliente.nombre, Pedido.total).join(Cliente).filter(func.extract('month', Pedido.fecha) == num).all()
        else:
            dia_ing = DIAS.get(valor)
            if dia_ing:
                tipo, busqueda = "Día", valor.capitalize()
                resultados = db.session.query(Pedido.fecha, Cliente.nombre, Pedido.total).join(Cliente).filter(func.date_format(Pedido.fecha, '%W') == dia_ing).all()
            else:
                flash("No se encontraron resultados. Verifique el nombre del mes o día.")
        
        total = sum(r.total for r in resultados)
        
    return render_template("consultas.html", resultados=resultados, total=total, busqueda=busqueda, tipo=tipo)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)