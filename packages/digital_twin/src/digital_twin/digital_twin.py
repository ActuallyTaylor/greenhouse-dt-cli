import shelve

from greenhouse_lib.db_interface import InfluxDBInterface
from greenhouse_lib.models import GreenhouseAsset, LightSensorAsset, LightSwitchAsset, ShelfAsset
from greenhouse_lib.repeat_timer_task import RepeatTimerTask



class DigitalTwin:
    step_timer: RepeatTimerTask

    light_sensor: LightSensorAsset
    light_switch: LightSwitchAsset

    shelves: list[ShelfAsset]

    greenhouse: GreenhouseAsset

    def __init__(self):
        self.db_interface = InfluxDBInterface()

        self.step_timer = RepeatTimerTask(1, self.step)

        self.light_sensor = LightSensorAsset(id=0, sensor_value=500)
        self.light_switch = LightSwitchAsset(id=0, power_state=False)

        self.shelves = []

        self.greenhouse = GreenhouseAsset(light_sensor=self.light_sensor, light_switch=self.light_switch, shelves=self.shelves)

    def step(self):
        # Run one loop of the Digital Twin's MAPE-K process
        pass

    def monitor(self):
        """
        Read data from InfluxDB and update the environment
        :return:
        """

        total_light_measurements = 0
        total_light_value = 0

        for shelf in self.greenhouse.shelves:
            # Because of a limitation in our implementation of the CLI (and a lack of time atm) we are averaging
            # temperature and humidity values from each of the plants on a shelf. In a future implementation, this should
            # be altered to take a shelf only temperature and humidity reading from just a shelf.
            total_temperature_measurements = 0
            total_temperature = 0

            total_humidity_measurements = 0
            total_humidity = 0

            for pot in shelf.pots:
                data = self.db_interface.read_snapshot(shelf.id, pot.id)

                if data.moisture:
                    pot.moisture_sensor.sensor_value = data.moisture
                else:
                    print(f"Failed to retrieve moisture for pot {pot.id} on shelf {shelf.id}")

                if data.nitrogen:
                    pot.nitrogen_sensor.sensor_value = data.nitrogen
                else:
                    print(f"Failed to retrieve nitrogen for pot {pot.id} on shelf {shelf.id}")

                if data.ph_level:
                    pot.nitrogen_sensor.sensor_value = data.ph_level
                else:
                    print(f"Failed to retrieve the ph level for pot {pot.id} on shelf {shelf.id}")

                if data.temperature:
                    total_temperature_measurements += 1
                    total_temperature += data.temperature
                else:
                    print(f"Failed to retrieve temperature for pot {pot.id} on shelf {shelf.id}")

                if data.humidity:
                    total_humidity_measurements += 1
                    total_humidity += data.humidity
                else:
                    print(f"Failed to retrieve humidity for pot {pot.id} on shelf {shelf.id}")

                if data.light:
                    total_light_measurements += 1
                    total_light_value += data.light
                else:
                    print(f"Failed to retrieve light for pot {pot.id} on shelf {shelf.id}")

            average_temperature = total_temperature / total_temperature_measurements
            average_humidity = total_humidity / total_humidity_measurements

            shelf.temp_humid_sensor.temperature_value = average_temperature
            shelf.temp_humid_sensor.humidity_value = average_humidity

        self.greenhouse.light_sensor.sensor_value = total_light_measurements

    def analyze(self):
        pass

    def predict(self):
        pass

    def execute(self):
        pass