from datetime import datetime, timedelta

from cli.api_interface import APIInterface
from greenhouse_lib import GLOBAL_DAY_LENGTH
from greenhouse_lib.db_interface import  DBConnectionError, InfluxDBInterface, PlantSnapshot
from greenhouse_lib.model.models import DecisionOutput, PumpControlOutput
from greenhouse_lib.model.plant_model import PlantModel
from greenhouse_lib.repeat_timer_task import RepeatTimerTask

from greenhouse_lib.simulation_parameters import water_pump_parameters, nutrient_pump_parameters


class CLIState:
    def __init__(self, 
                    shelf_id: int, 
                    pot_id: int, 
                    plant_model: PlantModel
                    ):
        self.shelf_id = shelf_id
        self.pot_id = pot_id

        self.plant_model = plant_model

        # Set the initial stress value.
        self.stress = self.plant_model.stress()

        self.pump_water_until = datetime.now()
        self.pump_nutrient_until = datetime.now()

        self.run = False

        self.db_interface = InfluxDBInterface()
        self.db_connected = True

        self.sim_timer = RepeatTimerTask(int(GLOBAL_DAY_LENGTH.total_seconds()), self.step)
        self.last_timer_count = 0

        # How often to check for new decisions (Twice as often as we step the sim)
        self.decision_timer = RepeatTimerTask(int(GLOBAL_DAY_LENGTH.total_seconds() / 2), self.check_decisions)

        # Send a snapshot three times a day to keep the system up to date
        self.snapshot_timer = RepeatTimerTask(int(GLOBAL_DAY_LENGTH.total_seconds() / 3), self.send_snapshot)

        # Immediately send a snapshot for network scanning to pick up
        self.send_snapshot()

    def step(self):
        # Step the model one time step forward
        self.plant_model.step()

        # Update the CLI state's stress
        self.stress = self.plant_model.stress()

        # Send an updated snapshot to the CLI
        self.send_snapshot()

    def check_decisions(self):
        # Get the decision that was made by the digital twin
        water_decision, nutrient_decision = APIInterface().get_available_decisions(self.shelf_id, self.pot_id)
        light_status = APIInterface().get_light_status()

        if water_decision is None:
            water_decision = PumpControlOutput.NONE

        if nutrient_decision is None:
            nutrient_decision = PumpControlOutput.NONE

        if light_status is None:
            light_status = False

        decision = DecisionOutput(water_decision, nutrient_decision, light_status)

        self.plant_model.apply_decision(decision)

        if water_decision is not PumpControlOutput.NONE:
            self.pump_water_until = datetime.now() + timedelta(seconds=water_decision.value)

        if nutrient_decision is not PumpControlOutput.NONE:
            self.pump_nutrient_until = datetime.now() + timedelta(seconds=nutrient_decision.value)

        self.send_snapshot()

    def send_snapshot(self):
        snapshot = PlantSnapshot(self.shelf_id,
                                 self.pot_id,
                                 self.stress,
                                 self.plant_model.environment.nitrogen,
                                 self.plant_model.environment.moisture,
                                 self.plant_model.environment.light,
                                 self.plant_model.environment.ph_level,
                                 self.plant_model.environment.temperature,
                                 self.plant_model.environment.relative_humidity,
                                 )

        try:
            self.db_interface.write_snapshot(snapshot)
        except DBConnectionError:
            self.db_connected = False


    def get_health(self) -> float:
        return self.stress

    def play_pause(self):
        self.run = not self.run
        if self.run:
            self.sim_timer.run()
            self.decision_timer.run()
            self.snapshot_timer.run()
        else:
            self.sim_timer.pause()
            self.decision_timer.pause()
            self.snapshot_timer.pause()


    def get_timer(self):
        return self.sim_timer.get_timer()

    def water(self):
        new_moisture = self.plant_model.environment.moisture + 0.2
        self.plant_model.update(moisture=new_moisture)
        self.pump_water_until = datetime.now() + timedelta(seconds=3)

    def fertilize(self):
        new_nitrogen = self.plant_model.environment.nitrogen + 0.5
        self.plant_model.update(nitrogen=new_nitrogen)
        self.pump_nutrient_until = datetime.now() + timedelta(seconds=3)


    def stop_sim(self): 
        self.sim_timer.kill()
