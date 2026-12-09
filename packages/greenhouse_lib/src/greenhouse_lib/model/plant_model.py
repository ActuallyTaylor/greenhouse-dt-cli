from greenhouse_lib.model.models import ActionStrategy, DepletionStrategy, GrowthStrategy, PlantEnvironment, PlantParameters, PlantModelTuner, DecisionOutput
from greenhouse_lib.model.plant_util import plant_stress

from threading import Lock

class PlantModel:
    """
    A model of a plant that uses growth and depletion strategies
    This model uses a `ActionStrategy` and `DepletionStrategy` to slowly deplete the values in the plant.
    """

    plant: PlantParameters
    action_strategy: ActionStrategy
    growth_strategy: GrowthStrategy
    depletion_strategy: DepletionStrategy
    environment: PlantEnvironment


    def __init__(self, plant: PlantParameters, action_strategy: ActionStrategy, growth_strategy: GrowthStrategy,
                 depletion_strategy: DepletionStrategy, environment: PlantEnvironment = PlantEnvironment(), tuner: PlantModelTuner = PlantModelTuner()):
        self.plant = plant
        self.action_strategy = action_strategy
        self.growth_strategy = growth_strategy
        self.depletion_strategy = depletion_strategy
        self.environment = environment
        self.tuner = tuner
        self.lock = Lock()
        
        from greenhouse_lib.model.depletion.depletion_teacher import DepletionTeacher
        self.depletion_teacher = DepletionTeacher(plant)

    def replace_action_strategy(self, action_strategy: ActionStrategy):
        with self.lock:
            self.action_strategy = action_strategy
            self.action_strategy.update(self.environment)

    def remember_depletion(self, temperature: float, humidity: float, nitrogen: float, moisture: float, light: float, ph_level: float):
        new_env = PlantEnvironment()
        new_env.update(
            temperature, humidity, nitrogen, moisture, light, ph_level
        )
        self.depletion_teacher.remember(self.environment, new_env)

    def train_and_replace_depletion(self):
        self._train_depletion()
        self._eval_and_replace_depletion()

    def _train_depletion(self):
        if self.depletion_teacher.training_size() < 200:
            return
        self.depletion_teacher.train(10, 100)

    def _eval_and_replace_depletion(self):
        if len(self.depletion_teacher.eval_memory) < 50:
            return False
        baseline = self.depletion_teacher.eval(model=self.depletion_strategy)
        learned = self.depletion_teacher.eval()

        if learned < baseline:
            self.depletion_strategy = self.depletion_teacher.model
            return True

        return False

    def update_with_deltas(self,
               temperature_delta: float | int | None = None,
               humidity_delta: float | int | None = None,
               nitrogen_delta: float | int | None = None,
               moisture_delta: float | int | None = None,
               light_delta: float | int | None = None,
               ph_level_delta: float | int | None = None
               ):
        """
        Provide the plant model with new true values.
        :param temperature_delta: A delta to adjust the temperature in degrees Celsius
        :param humidity_delta: A delta to adjust relative humidity percentage
        :param nitrogen_delta: A delta to adjust the level of nitrogen in the soil, parts per million (ppm)
        :param moisture_delta: A delta to adjust relative moisture % of the soil
        :param light_delta: A delta to adjust the light level in Photosynthetic Photon Flux Density (PPFD), µmol/m²/s.
        :param ph_level_delta: A delta to adjust the ph level of the soil (0-14)
        """
        # Update the environment with the deltas
        self.environment.apply_delta(temperature_delta, humidity_delta, nitrogen_delta, moisture_delta, light_delta, ph_level_delta)

        # Apply the updated environment to the action strategy
        with self.lock:
            self.action_strategy.update(self.environment)


    def update(self,
               temperature: float | int | None = None,
               humidity: float | int | None = None,
               nitrogen: float | int | None = None,
               moisture: float | int | None = None,
               light: float | int | None = None,
               ph_level: float | int | None = None
               ):
        """
        Provide the plant model with new true values.
        :param temperature: The temperature in degrees Celsius
        :param humidity: The relative humidity percentage
        :param nitrogen: Current level of nitrogen in the soil, parts per million (ppm)
        :param moisture: Relative moisture % of the soil
        :param light: Current light level in Photosynthetic Photon Flux Density (PPFD), µmol/m²/s.
        :param ph_level: Current ph level of the soil (0-14)
        """
        with self.lock:
            self.environment.update(temperature, humidity, nitrogen, moisture, light, ph_level)
            self.action_strategy.update(self.environment)

    def update_env(self, environment: PlantEnvironment):
        self.update(
            environment.temperature, 
            environment.relative_humidity, 
            environment.nitrogen, 
            environment.moisture, 
            environment.light,
            environment.ph_level
        )

    def step(self):
        """
        Step the plant model one time step forward.
        :return:
        """
        # Deplete the resources in the environment.
        self.environment = self.depletion_strategy.step(self.environment)

        # Update the growth strategy with our new nitrogen and moisture guesses.
        
        with self.lock:
            self.action_strategy.update(self.environment)

    def apply_decision(self, decisions: DecisionOutput):
        """
        Applies a decision from an external source.
        :param decisions: The decision to apply to the plant model
        """
        # Update the environment with the decisions we just made.
        self.environment = self.growth_strategy.apply_decision(decisions, self.environment)

    def decide(self) -> DecisionOutput:
        """
        Decide what controls the plant currently needs
        :return:
        """
        # Make decisions based on the current environment.
        
        with self.lock:
            decisions = self.action_strategy.decide()
        # Update the environment with the decisions we just made.
        self.environment = self.growth_strategy.apply_decision(decisions, self.environment)
        return decisions

    def stress(self):
        return plant_stress(self.plant, self.environment, self.tuner)
    