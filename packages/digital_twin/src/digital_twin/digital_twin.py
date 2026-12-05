from greenhouse_lib.models import GreenhouseAsset, LightSensorAsset, LightSwitchAsset, ShelfAsset
from greenhouse_lib.repeat_timer_task import RepeatTimerTask



class DigitalTwin:
    step_timer: RepeatTimerTask

    light_sensor: LightSensorAsset
    light_switch: LightSwitchAsset

    shelves: list[ShelfAsset]

    greenhouse: GreenhouseAsset

    def __init__(self):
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
        pass

    def analyze(self):
        pass

    def predict(self):
        pass

    def execute(self):
        pass