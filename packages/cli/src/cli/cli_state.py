from collections.abc import Callable
from datetime import datetime, timedelta
from threading import Lock, Thread
from time import sleep

from cli.db_interface import DBConnectionError, InfluxDBInterface, PlantSnapshot
from greenhouse_lib.model.models import PlantModel


class RepeatTimerTask:
    """
    Schedules a repeated task to be triggered every X seconds.
    Runs in a separate thread to maintain UI responsiveness
    """
    def __init__(self, reset_value: int, fn: Callable):
        self.lock = Lock()
        self.step_timer = reset_value
        self.reset_value = reset_value
        self.fn = fn
        self.thread = None
        self.running = False
        self.alive = True

    def run(self):
        if self.running or self.thread is not None:
            self.resume()
        self.thread = Thread(target=self._cycle)
        self.thread.start()
        self.running = True

    def resume(self):
        with self.lock:
            self.running = True

    def pause(self):
        with self.lock:
            self.running = False

    def get_timer(self) -> int:
        with self.lock:
            return self.step_timer

    def kill(self):
        with self.lock:
            self.alive = False

    def _cycle(self):
        while True:
            with self.lock:
                if not self.alive:
                    break
                if self.running:
                    self.step_timer -= 1
                    if self.step_timer == 0:
                        self.step_timer = self.reset_value
                        self.fn.__call__()

            sleep(1)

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

        self.timescale = 3600 # 1 second simulates 1 hour, currently unused
        self.run = False

        self.db_interface = InfluxDBInterface()
        self.db_connected = True

        self.sim_timer = RepeatTimerTask(8, self.step)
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
