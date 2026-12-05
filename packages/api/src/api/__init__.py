from apiflask import APIFlask
from digital_twin.digital_twin import DigitalTwin
from greenhouse_lib.repeat_timer_task import RepeatTimerTask
from greenhouse_lib.db_interface import InfluxDBInterface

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

class API:
    """
    A class that has the API's core run loops. It is accessed through a singleton to prevent duplicated copies.
    """
    instance = None

    def __new__(cls):
        if cls.instance is None:
            cls.instance = super().__new__(cls)
        return cls.instance


    network_scan_task: RepeatTimerTask
    greenhouse_digital_twin: DigitalTwin

    def __init__(self):
        network_scan_task = RepeatTimerTask(10, self.scan_network)

        greenhouse_digital_twin = DigitalTwin()

    def scan_network(self):
        pass

def main() -> None:
    app.run()
