from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, RadioField, SelectMultipleField, widgets
from wtforms.validators import DataRequired, NumberRange
from wtforms.fields import DateField

class PizzaForm(FlaskForm):
    nombre = StringField('Nombre', validators=[DataRequired(message="El nombre es obligatorio")])
    direccion = StringField('Dirección', validators=[DataRequired(message="La dirección es obligatoria")])
    telefono = StringField('Teléfono', validators=[DataRequired(message="El teléfono es obligatorio")])
    fecha_pedido = DateField('Fecha del Pedido', format='%Y-%m-%d', 
                            validators=[DataRequired(message="Selecciona una fecha")])

    tamano = RadioField('Tamaño Pizza', choices=[
        ('40', 'Chica $40'),
        ('80', 'Mediana $80'),
        ('120', 'Grande $120')
    ], validators=[DataRequired(message="Selecciona un tamaño")])

    ingredientes = SelectMultipleField(
        'Ingredientes',
        choices=[
            ('Jamon', 'Jamón $10'),
            ('Pina', 'Piña $10'),
            ('Champi', 'Champiñones $10')
        ],
        option_widget=widgets.CheckboxInput(),
        widget=widgets.ListWidget(prefix_label=False)
    )

    num_pizzas = IntegerField('Num de Pizzas', validators=[
        DataRequired(message="Indica cuántas pizzas"),
        NumberRange(min=1, message="Mínimo debe ser 1 pizza")
    ])