from apiflask import APIFlask
from digital_twin.digital_twin import DigitalTwin

app = APIFlask("greenhouse_dt_api")

# Import and register all blueprints
from api.routes import (
    plant_bp,
    pot_bp,
    pump_bp,
    light_switch_bp,
    light_sensor_bp,
    moisture_sensor_bp,
    nitrogen_sensor_bp,
    temperature_humidity_sensor_bp,
    shelf_bp,
)

app.register_blueprint(plant_bp)
app.register_blueprint(pot_bp)
app.register_blueprint(pump_bp)
app.register_blueprint(light_switch_bp)
app.register_blueprint(light_sensor_bp)
app.register_blueprint(moisture_sensor_bp)
app.register_blueprint(nitrogen_sensor_bp)
app.register_blueprint(temperature_humidity_sensor_bp)
app.register_blueprint(shelf_bp)

class TwinSingleton(DigitalTwin):
    instance = None

    def __new__(cls):
        if cls.instance is None:
            cls.instance = super().__new__(cls)
        return cls.instance

def main() -> None:
    app.run()
