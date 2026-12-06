import itertools

from apiflask import APIFlask

import greenhouse_lib
from digital_twin.digital_twin import DigitalTwin
from greenhouse_lib.models import ShelfAsset, PotAsset, PumpAsset, PlantAsset, MoistureSensorAsset, NitrogenSensorAsset, \
    PHSensorAsset, TempHumiditySensorAsset
from greenhouse_lib.repeat_timer_task import RepeatTimerTask
from greenhouse_lib.db_interface import InfluxDBInterface, PlantSnapshot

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
    pump_ids = itertools.count(1)
    plant_ids = itertools.count(1)
    moisture_sensor_ids = itertools.count(1)
    nitrogen_sensor_ids = itertools.count(1)
    ph_sensor_ids = itertools.count(1)
    temp_humid_sensor_ids = itertools.count(1)

    def __new__(cls):
        if cls.instance is None:
            cls.instance = super().__new__(cls)
        return cls.instance

    db_interface: InfluxDBInterface
    network_scan_task: RepeatTimerTask
    greenhouse_digital_twin: DigitalTwin

    def __init__(self):
        self.db_interface = InfluxDBInterface()

        self.network_scan_task = RepeatTimerTask(10, self.scan_network)
        self.network_scan_task.run()

        self.greenhouse_digital_twin = DigitalTwin()

    def create_pot(self, shelf: ShelfAsset, pot: int, snapshot: PlantSnapshot) -> PotAsset:
        pump = PumpAsset(id=next(self.pump_ids), power_state=False)
        plant = PlantAsset(id=next(self.plant_ids), family="tomato")
        moisture_sensor = MoistureSensorAsset(id=next(self.moisture_sensor_ids), sensor_value=snapshot.moisture if snapshot.moisture is not None else 0)
        nitrogen_sensor = NitrogenSensorAsset(id=next(self.nitrogen_sensor_ids), sensor_value=snapshot.nitrogen if snapshot.nitrogen is not None else 0)
        ph_sensor = PHSensorAsset(id=next(self.ph_sensor_ids), sensor_value=snapshot.ph_level if snapshot.ph_level is not None else 0)

        pot = PotAsset(id=pot, plant=plant, pump=pump, moisture_sensor=moisture_sensor, nitrogen_sensor=nitrogen_sensor, ph_sensor=ph_sensor)
        shelf.pots.append(pot)
        return pot

    def create_shelf(self, shelf: int, snapshot: PlantSnapshot) -> ShelfAsset:
        temp_humid_sensor = TempHumiditySensorAsset(
            id=next(self.temp_humid_sensor_ids),
            temperature_value=snapshot.temperature if snapshot.temperature is not None else 0,
            humidity_value=snapshot.humidity if snapshot.humidity is not None else 0,
            sensor_value=0
        )

        return ShelfAsset(id=shelf, temp_humid_sensor=temp_humid_sensor, pots=[])

    def scan_network(self):
        print("Scanning network...")
        active_plants = self.db_interface.read_active_plants()

        for possible_plant in active_plants:
            shelf = self.greenhouse_digital_twin.greenhouse.shelf(possible_plant.shelf)

            if shelf is None:
                # Shelf and pot need to be created
                # Get the current state of the pot on the database
                snapshot = self.db_interface.read_snapshot(possible_plant.shelf, possible_plant.pot)

                shelf = self.create_shelf(possible_plant.shelf, snapshot)
                pot = self.create_pot(shelf, possible_plant.pot, snapshot)

                self.greenhouse_digital_twin.greenhouse.shelves.append(shelf)

                print(
                    f"Added pot {pot.id} in shelf {shelf.id} with sensors: temp & humid ({shelf.temp_humid_sensor.id}) moisture ({pot.moisture_sensor.id}), nitrogen ({pot.nitrogen_sensor.id}, ph ({pot.ph_sensor.id}).")
                pass
            else:
                # Shelf exists, check to see if the pot already exists
                pot = shelf.pot(possible_plant.pot)

                if pot is None:
                    # Pot does not exist
                    # Get the current state of the pot on the database
                    snapshot = self.db_interface.read_snapshot(shelf.id, possible_plant.pot)
                    pot = self.create_pot(shelf, possible_plant.pot, snapshot)
                    print(f"Added pot {pot.id} in shelf {shelf.id} with sensors: moisture ({pot.moisture_sensor.id}), nitrogen ({pot.nitrogen_sensor.id}, ph ({pot.ph_sensor.id}).")



def main() -> None:
    api = API()
    app.run()
