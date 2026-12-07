from datetime import datetime, timedelta

from greenhouse_lib import GLOBAL_DAY_LENGTH
from greenhouse_lib.db_interface import  DBConnectionError, InfluxDBInterface, PlantSnapshot
from greenhouse_lib.model.models import PlantModel
from greenhouse_lib.repeat_timer_task import RepeatTimerTask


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

        self.pump_until = datetime.now()

        self.run = False

        self.db_interface = InfluxDBInterface()
        self.db_connected = True

        self.sim_timer = RepeatTimerTask(int(GLOBAL_DAY_LENGTH.total_seconds()), self.step)
        self.last_timer_count = 0

    def step(self):
        # Step the model one time step forward
        self.plant_model.step()

        # Update the CLI state's stress
        self.stress = self.plant_model.stress()

        snapshot = PlantSnapshot(self.shelf_id,
                                 self.pot_id, 
                                 self.stress, 
                                 self.plant_model.environment.temperature,
                                 self.plant_model.environment.relative_humidity,
                                 self.plant_model.environment.nitrogen,
                                 self.plant_model.environment.moisture,
                                 self.plant_model.environment.light,
                                 self.plant_model.environment.ph_level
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
        else:
            self.sim_timer.pause()

    def get_timer(self):
        return self.sim_timer.get_timer()

    def water(self):
        new_moisture = self.plant_model.environment.moisture + 0.2
        self.plant_model.update(moisture=new_moisture)
        self.pump_until = datetime.now() + timedelta(seconds=3)

    def fertilize(self):
        new_nitrogen = self.plant_model.environment.nitrogen + 0.5
        self.plant_model.update(nitrogen=new_nitrogen)

    def stop_sim(self): 
        self.sim_timer.kill()
