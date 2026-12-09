from collections import Counter
from datetime import datetime, timedelta
import random
import torch

from digital_twin.dqn_trainer import DQNTrainer, TrainingMemory
from greenhouse_lib import GLOBAL_DAY_LENGTH
from greenhouse_lib.db_interface import InfluxDBInterface, PlantSnapshot
from greenhouse_lib.model.action.basic_strategy import BasicActionStrategy
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.depletion.learning_strategy import LearningDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.model.models import PumpControlOutput, PlantEnvironment, PumpBonuses, PumpPack, \
    ParameterPack, PlantParameters
from greenhouse_lib.model.plant_model import PlantModel
from greenhouse_lib.models import GreenhouseAsset, LightSensorAsset, LightSwitchAsset, ShelfAsset, PotAsset, PumpAsset
from greenhouse_lib.repeat_timer_task import RepeatTimerTask
from greenhouse_lib.simulation_parameters import tomato_parameters, water_pump_parameters, nutrient_pump_parameters
from greenhouse_lib.training_memory import Transition

LIGHT_BULB_POWER = 500

# MARK: Plant Definitions
tomato_parameters = PlantParameters(
    # Ideal range for VDP for a tomato: https://vpdcharts.com/ideal-vpd-for-tomatoes/
    vpd=ParameterPack(min=0.8, max=1.2),
    # Ideal range for nitrogen ppm: https://extension.colostate.edu/resource/vegetable-gardening-nitrogen-recommendations/
    nitrogen=ParameterPack(min=15,max=40),
    # Ideal range for tomato soil: https://lawngardenpro.com/how-wet-should-tomato-plant-soil-be/
    moisture=ParameterPack(min=50, max=70),
    # Ideal ph range for tomato soil: https://extension.rutgers.edu/fs678
    ph=ParameterPack(min=6, max=6.5),
    # Idea light range for tomatoes: https://www.thriveagritech.com/blog-posts/tomato-lighting-requirements-greenhouse-dli-ppfd-guide
    light=ParameterPack(min=400,max=600)
)

# How much a single pump effects the environment, based on information in https://hort.cornell.edu/greenhouse/crops/factsheets/FertilizerCalculations.pdf
# The nutrient pump is a 1:200 injector containing 3.79 liters of 150 ppm nitrogen. Pump lengths were derived from a chemical engineer's best guess.
# We are assuming that the plants are potted in 6kg of dry weight soil (1 12 inch pot)
#
# Math:
# 3.79 liters of 150 ppm nitrogen
# 1 ppm ~= 1 mg/l
# 75 ml / 1,000 ml = 0.075 l
# 150 mg/l * 0.075 l = 11.25 mg
#
# To convert back to PPM we need the soil weight (6 kg)
# 11.25 mg / 6 kg =  1.875 mg / kg
# 1 ppm = 1 mg / kg
# 1.875 mg / kg = 1.875 ppm
nutrient_pump_parameters = PumpPack(
    # 250 mL, 6.25 ppm into soil
    long=PumpBonuses(nitrogen=ParameterPack(min=5.25, max=7.25), moisture=ParameterPack(min=3.66, max=4.66)),
    # 125 mL, 3.125 ppm into soil
    medium=PumpBonuses(nitrogen=ParameterPack(min=2.125, max=4.125), moisture=ParameterPack(min=1.58, max=2.58)),
    # 75 mL, 1.875 ppm into soil
    short=PumpBonuses(nitrogen=ParameterPack(min=0.875, max=2.875), moisture=ParameterPack(min=0.75, max=1.5))
)

# Assuming 6kg dry weight of soil (1 12 inch pot)
# 125 ml = 125 g / 6,000 g = 0.02083333333 * 100 = 2.08%
water_pump_parameters = PumpPack(
    # 250 mL, 4.16 %
    long=PumpBonuses(nitrogen=ParameterPack(min=0, max=0), moisture=ParameterPack(min=3.66, max=4.66)),
    # 125 mL, 2.08 %
    medium=PumpBonuses(nitrogen=ParameterPack(min=0, max=0), moisture=ParameterPack(min=1.58, max=2.58)),
    # 75 mL, 1.25 %
    short=PumpBonuses(nitrogen=ParameterPack(min=0, max=0), moisture=ParameterPack(min=0.75, max=1.5))
)

def train_plant_action_model(trainer: DQNTrainer, plant: PlantModel):
    is_improvement = trainer.train_and_compare(plant)

    if is_improvement:
        new_strategy = torch.load(f"checkpoints/checkpoint-{trainer.position[0]}-{trainer.position[1]}.pt", weights_only=False)
        plant.replace_action_strategy(new_strategy)

class DigitalTwin:
    """
    A digital twin with an internal MAPE-K loop for predicting the health of plants within a physical greenhouse.
    """
    step_timer: RepeatTimerTask

    light_sensor: LightSensorAsset
    light_switch: LightSwitchAsset

    shelves: list[ShelfAsset]

    greenhouse: GreenhouseAsset

    decision_memory = TrainingMemory()

    learning_depletion_model = LearningDepletionStrategy(tomato_parameters)

    simulations: dict[tuple[int, int], PlantModel]

    available_decisions: dict[tuple[int, int], tuple[PumpControlOutput, PumpControlOutput]]

    last_run_time: datetime | None = None

    def __init__(self):
        self.db_interface = InfluxDBInterface()

        self.step_timer = RepeatTimerTask(int(GLOBAL_DAY_LENGTH.total_seconds()), self.step)
        self.step_timer.run()

        self.set_light(True)

        self.shelves = []
        self.available_decisions = {}
        self.simulations = {}
        self.decision_results: dict[tuple[int, int], Transition | None] = {}
        self.depletion_results: dict[tuple[int, int], PlantEnvironment | None] = {}
        
        # slow timer tasks for training depletion/action models
        self.depletion_tasks = []
        self.action_tasks = []
        self.dqn_trainers = []

        self.greenhouse = GreenhouseAsset(light_sensor=self.light_sensor, light_switch=self.light_switch, shelves=self.shelves)


    def set_light(self, power_state: bool):
        self.light_sensor = LightSensorAsset(id=0, sensor_value=LIGHT_BULB_POWER if power_state else 0)
        self.light_switch = LightSwitchAsset(id=0, power_state=power_state)

    def add_simulation_for(self, shelf: int, pot: int, snapshot: PlantSnapshot):
        basic_action_strategy = BasicActionStrategy(tomato_parameters)
        basic_growth_strategy = BasicGrowthStrategy(tomato_parameters, water_pump_parameters, nutrient_pump_parameters)
        basic_depletion_strategy = BasicDepletionStrategy(tomato_parameters)

        plant_environment = PlantEnvironment()
        plant_environment.update(
            snapshot.temperature,
            snapshot.humidity,
            snapshot.nitrogen,
            snapshot.moisture,
            snapshot.light,
            snapshot.ph_level
        )

        plant_model = PlantModel(tomato_parameters, basic_action_strategy, basic_growth_strategy,
                                       basic_depletion_strategy, environment=plant_environment)

        self.simulations[(shelf, pot)] = plant_model
        print(f"Added simulation for plant {pot} on shelf {shelf}")

        depletion_updater = RepeatTimerTask(300, plant_model.train_and_replace_depletion)
        self.depletion_tasks.append(depletion_updater)
        depletion_updater.run()

        plant_action_trainer = DQNTrainer((shelf, pot),
            epsilon_scheduler=lambda e, i: 0.999 ** i,
            temperature_scheduler=lambda t, i: 5 * (0.9995 ** i))
        self.dqn_trainers.append(plant_action_trainer)
        train_action_task = RepeatTimerTask(1500, train_plant_action_model, [plant_action_trainer, plant_model])
        self.action_tasks.append(train_action_task)
        train_action_task.run()

    def step(self):
        # Run one loop of the Digital Twin's MAPE-K process
        self.monitor()
        self.analyze()
        self.plan_and_execute()

    def monitor(self):
        """
        Read data from InfluxDB and update the asset digital twin's asset models.
        """

        total_light_measurements = 0
        total_light_value = 0

        for shelf in self.greenhouse.shelves:
            # Because of a limitation in our implementation of the CLI (and a lack of time atm) we are averaging
            # temperature and humidity values from each of the plants on a shelf. In a future implementation, this
            # should be altered to take a shelf only temperature and humidity reading from just a shelf.
            total_temperature_measurements = 0
            total_temperature = 0

            total_humidity_measurements = 0
            total_humidity = 0

            for pot in shelf.pots:
                data = self.db_interface.read_snapshot(shelf.id, pot.id)

                if data.moisture:
                    if pot.moisture_sensor.sensor_value != data.moisture:
                        pot.moisture_sensor.sensor_value = data.moisture
                        try:
                            pot_decision_result = self.decision_results[(shelf.id, pot.id)]
                            if pot_decision_result and pot_decision_result.next_state is None:
                                # Abusing this data structure to hold onto moisture/nitrogen until we have both
                                self.decision_results[(shelf.id, pot.id)] = Transition(
                                    state=pot_decision_result.state, 
                                    action=pot_decision_result.action, 
                                    next_state=data.moisture,
                                    reward=pot_decision_result.reward
                                )
                        except KeyError:
                            pass
                    else:
                        print(f"Moisture has not changed for {pot.id} on shelf {shelf.id}")
                else:
                    print(f"Failed to retrieve moisture for pot {pot.id} on shelf {shelf.id}")

                if data.nitrogen:
                    if pot.nitrogen_sensor.sensor_value != data.nitrogen:
                        pot.nitrogen_sensor.sensor_value = data.nitrogen
                        try:
                            pot_decision_result = self.decision_results[(shelf.id, pot.id)]
                            if pot_decision_result and pot_decision_result.reward is None:
                                self.decision_results[(shelf.id, pot.id)] = Transition(
                                    state=pot_decision_result.state, 
                                    action=pot_decision_result.action, 
                                    next_state=pot_decision_result.next_state,
                                    reward=data.nitrogen
                                )
                        except KeyError:
                            pass
                    else:
                        print(f"Nitrogen has not changed for {pot.id} on shelf {shelf.id}")
                else:
                    print(f"Failed to retrieve nitrogen for pot {pot.id} on shelf {shelf.id}")

                if data.ph_level:
                    if pot.ph_sensor.sensor_value != data.ph_level:
                        pot.ph_sensor.sensor_value = data.ph_level
                    else:
                        print(f"PH Level has not changed for {pot.id} on shelf {shelf.id}")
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


            if shelf.temp_humid_sensor:
                if total_temperature_measurements > 0:
                    average_temperature = total_temperature / total_temperature_measurements

                    if average_temperature != shelf.temp_humid_sensor.temperature_value:
                        shelf.temp_humid_sensor.temperature_value = average_temperature
                    else:
                        print(f"Temperature has not changed for shelf {shelf.id}")

                if total_humidity_measurements > 0:
                    average_humidity = total_humidity / total_humidity_measurements

                    if average_humidity != shelf.temp_humid_sensor.humidity_value:
                        shelf.temp_humid_sensor.humidity_value = average_humidity
                    else:
                        print(f"Humidity has not changed for shelf {shelf.id}")
            else:
                print(f"Not updating temperature and humidity for shelf {shelf.id}, no sensor created")

        if self.greenhouse.light_sensor.sensor_value != total_light_measurements:
            self.greenhouse.light_sensor.sensor_value = total_light_measurements

    def analyze(self):
        """
        Analyze the current asset models and update the simulation with any drifted values.

        Diverging from normal MAPE-K, this analyze loop does perform state updates that resemble an adaptive action.
        Drift correction is applied, which matches the digital twin's simulation values to the real world, giving it
        a better baseline to start from for it's planning.
        """
        # The light level is a greenhouse level variable, so get it once here.
        greenhouse_light_level = self.greenhouse.light_sensor.sensor_value

        # Analyze and half plan loop. Looks at all of the assets we monitored in the previous steps and apply
        # the drift control adaptive action.
        for shelf in self.greenhouse.shelves:
            # Humidity and temperature are shelf level variables, so get them once here
            shelf_temperature = self.greenhouse.light_sensor.sensor_value
            shelf_humidity = self.greenhouse.light_sensor.sensor_value

            for pot in shelf.pots:
                # Get the simulation that corresponds to this shelf and pot
                simulation = self.simulations.get((shelf.id, pot.id))


                if simulation:
                    old_state = simulation.environment.copy()

                    # Analyze the sensors to figure out how far our internal simulation has drifted from the real
                    # values detected by the sensors on the plants.
                    temperature_drift = shelf_temperature - simulation.environment.temperature
                    humidity_drift = shelf_humidity - simulation.environment.relative_humidity

                    nitrogen_drift = pot.nitrogen_sensor.sensor_value - simulation.environment.nitrogen
                    moisture_drift = pot.moisture_sensor.sensor_value - simulation.environment.moisture
                    ph_drift = pot.ph_sensor.sensor_value - simulation.environment.ph_level
                    light_drift = greenhouse_light_level - simulation.environment.light

                    # TODO: Publish these drift numbers to influxdb

                    # MARK: Adaptive Action -> Apply drift correction to the parts of the simulation that are incorrect.
                    simulation.update_with_deltas(temperature_drift, humidity_drift, nitrogen_drift, moisture_drift,
                                                  light_drift, ph_drift)

                    try:
                        pot_decision_result = self.decision_results[(shelf.id, pot.id)]
                        if pot_decision_result:
                            if pot_decision_result.next_state is not None and \
                            pot_decision_result.reward is not None:
                                self.decision_results[(shelf.id, pot.id)] = None # clear the waiting status
                                end_moisture = pot_decision_result.next_state
                                end_nitrogen = pot_decision_result.reward
                                end_state = simulation.environment.copy()
                                end_state.update(moisture=end_moisture, nitrogen=end_nitrogen)
                                water_used = pot_decision_result.action % 4
                                nutrient_used = pot_decision_result.action // 4
                                
                                self.decision_memory.remember_transition(
                                    pot_decision_result.state,
                                    (water_used, nutrient_used), 
                                    end_state
                                )

                                print(f"Pot {shelf}.{pot} has logged {len(self.decision_memory)}")

                                self.depletion_results[(shelf.id, pot.id)] = end_state      # start waiting for depletion results
                        else: # if we aren't waiting for a decision result
                            if simulation.environment != old_state: # and changes have occured
                                pot_depletion = self.depletion_results[(shelf.id, pot.id)]
                                if pot_depletion:
                                    simulation.depletion_teacher.remember(
                                        pot_depletion,          # use the old (recorded) state here
                                        simulation.environment, # we can use current env because it was just updated
                                        eval=random.random() < 0.2  # set aside 20% of recorded values for evaluation
                                    )

                                    self.depletion_results[(shelf.id, pot.id)] = None
                    
                    except KeyError:
                        pass

                    # Update the simulation with the values we have just corrected. This predicts the current state of
                    # the plant, and will allow our plan loop to pick the right actions.
                    simulation.step()
                else:
                    print(f"No simulation has been created for pot {pot.id} on shelf {shelf.id}")

    def plan_and_execute(self):
        """
        A combined plan and execution loop.
        - Plan: Run the simulation and decide what the next best action for the health of the plant is
        - Execute: Store the value for the physical twin to pick up and execute locally.
        """
        light_decision_votes: list[bool] = []

        for shelf in self.greenhouse.shelves:
            for pot in shelf.pots:
                # Get the simulation that corresponds to this shelf and pot
                simulation = self.simulations.get((shelf.id, pot.id))

                print(f"deciding on action for plant {shelf}.{pot}...")

                if simulation:
                    # Plan
                    transition_start = simulation.environment.copy()
                    decision = simulation.decide()

                    # MARK: Adaptive Action -> Adaptive Control
                    print(f"Setting decision for plant {pot.id} on shelf {shelf.id}: water: {decision.water_pump}, nutrient: {decision.nutrient_pump}")
                    self.available_decisions[(shelf.id, pot.id)] = (decision.water_pump, decision.nutrient_pump)

                    decision_index = decision.water_pump.value + decision.nutrient_pump.value * 4
                    self.decision_results[(shelf.id, pot.id)] = Transition(transition_start, decision_index, None, None)

                    light_decision_votes.append(decision.light_on)

        # Count the votes for turning the lights on or off.
        if len(light_decision_votes) > 0:
            light_counts = Counter(light_decision_votes)
            light_decision = sorted(light_decision_votes, key=lambda x: -light_counts[x])[0]

            # MARK: Adaptive Action -> Adaptive Control
            self.greenhouse.light_switch.power_state = light_decision