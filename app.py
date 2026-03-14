from flask import Flask, render_template, request, redirect, url_for, flash
from config import DevelopmentConfig
from models import db, Cliente, Pizza, Pedido, DetallePedido
import forms
from sqlalchemy import func
import datetime

app = Flask(__name__)
app.config.from_object(DevelopmentConfig)

db.init_app(app)

# Lista temporal para el pedido en curso (Botón Agregar) [cite: 50]
detalles_temporal = []

# Diccionarios de mapeo para consultas [cite: 63, 65]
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
    
    # Lógica de "Ventas del día" para el panel lateral [cite: 12, 62]
    hoy = datetime.date.today()
    ventas_hoy = db.session.query(
        Cliente.nombre, 
        func.sum(Pedido.total).label('total_cliente')
    ).join(Pedido).filter(Pedido.fecha == hoy).group_by(Cliente.nombre).all()

    total_dia = db.session.query(func.sum(Pedido.total)).filter(Pedido.fecha == hoy).scalar() or 0

    if request.method == 'POST':
        # ACCIÓN: AGREGAR A TABLA TEMPORAL [cite: 47, 48]
        if 'agregar' in request.form:
            precio_base = int(form.tamano.data)
            costo_ingredientes = len(form.ingredientes.data) * 10
            subtotal = (precio_base + costo_ingredientes) * form.num_pizzas.data
            
            detalles_temporal.append({
                'id_temp': len(detalles_temporal) + 1,
                'tamano': dict(form.tamano.choices).get(form.tamano.data),
                'ingredientes': ", ".join([dict(form.ingredientes.choices).get(i) for i in form.ingredientes.data]),
                'num_pizzas': form.num_pizzas.data,
                'subtotal': subtotal,
                'raw_tamano': form.tamano.data,
                'raw_ingredientes': ",".join(form.ingredientes.data)
            })
            return redirect(url_for('index'))

        # ACCIÓN: GUARDAR EN BASE DE DATOS (TERMINAR) [cite: 51, 53]
        elif 'terminar' in request.form:
            if not detalles_temporal:
                flash("Error: No hay pizzas en el detalle.") [cite: 9]
                return redirect(url_for('index'))
            
            try:
                gran_total = sum(p['subtotal'] for p in detalles_temporal)
                
                # Guardar Cliente [cite: 55, 56, 57]
                nuevo_cliente = Cliente(
                    nombre=form.nombre.data,
                    direccion=form.direccion.data,
                    telefono=form.telefono.data
                )
                db.session.add(nuevo_cliente)
                db.session.flush()

                # Guardar Pedido [cite: 58, 59]
                nuevo_pedido = Pedido(
                    id_cliente=nuevo_cliente.id_cliente,
                    fecha=form.fecha_pedido.data,
                    total=gran_total
                )
                db.session.add(nuevo_pedido)
                db.session.flush()

                # Guardar Detalles [cite: 67]
                for p in detalles_temporal:
                    piz = Pizza(tamano=p['tamano'], ingredientes=p['ingredientes'], precio=p['subtotal']/p['num_pizzas'])
                    db.session.add(piz)
                    db.session.flush()
                    
                    det = DetallePedido(
                        id_pedido=nuevo_pedido.id_pedido,
                        id_pizza=piz.id_pizza,
                        cantidad=p['num_pizzas'],
                        subtotal=p['subtotal']
                    )
                    db.session.add(det)

                db.session.commit()
                flash(f"¡Pedido Terminado! Importe total a pagar: ${gran_total}") [cite: 9, 52]
                detalles_temporal = [] 
                return redirect(url_for('index'))
            except Exception as e:
                db.session.rollback()
                flash(f"Error al procesar: {str(e)}")
                return redirect(url_for('index'))

    return render_template("index.html", form=form, detalles=detalles_temporal, 
                           ventas_hoy=ventas_hoy, total_dia=total_dia)

@app.route("/quitar/<int:id_temp>")
def quitar(id_temp):
    global detalles_temporal
    detalles_temporal = [p for p in detalles_temporal if p['id_temp'] != id_temp] [cite: 49, 50]
    return redirect(url_for('index'))

@app.route("/consultas", methods=['GET', 'POST'])
def consultas():
    resultados = []
    total_acumulado = 0
    busqueda = ""
    tipo = "" 

    if request.method == 'POST':
        valor = request.form.get('valor').lower()
        
        # BÚSQUEDA POR MES [cite: 61, 64, 65]
        if valor in MESES:
            tipo = "Mes"
            busqueda = valor.capitalize()
            num_mes = MESES.get(valor)
            resultados = db.session.query(Pedido.fecha, Cliente.nombre, Pedido.total)\
                .join(Cliente).filter(func.extract('month', Pedido.fecha) == num_mes).all()
        
        # BÚSQUEDA POR DÍA DE LA SEMANA [cite: 61, 63]
        else:
            dia_ingles = DIAS.get(valor)
            if dia_ingles:
                tipo = "Día"
                busqueda = valor.capitalize()
                resultados = db.session.query(Pedido.fecha, Cliente.nombre, Pedido.total)\
                    .join(Cliente).filter(func.date_format(Pedido.fecha, '%W') == dia_ingles).all()
            else:
                busqueda = valor
                flash("Búsqueda no válida. Intente con un mes o un día de la semana.") [cite: 9]
            
        total_acumulado = sum(r.total for r in resultados)
            
    return render_template("consultas.html", resultados=resultados, 
                           total=total_acumulado, busqueda=busqueda, tipo=tipo)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)