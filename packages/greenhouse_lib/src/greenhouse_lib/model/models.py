from enum import Enum
from random import uniform
from typing import NamedTuple


class ParameterPack:
    min: float
    max: float

    def __init__(self, min: float, max: float):
        self.min = min
        self.max = max

    def random(self):
        return uniform(self.min, self.max)


class PlantParameters:
    vpd: ParameterPack
    nitrogen: ParameterPack
    moisture: ParameterPack
    ph: ParameterPack
    light: ParameterPack

    def __init__(self, vpd: ParameterPack, nitrogen: ParameterPack, moisture: ParameterPack, ph: ParameterPack,
                 light: ParameterPack):
        self.vpd = vpd
        self.nitrogen = nitrogen
        self.moisture = moisture
        self.ph = ph
        self.light = light


class PumpBonuses:
    """
    How much a particular activation of a pump will affect the soil.
    """
    moisture: ParameterPack
    nitrogen: ParameterPack

    def __init__(self, moisture: ParameterPack, nitrogen: ParameterPack):
        self.nitrogen = nitrogen
        self.moisture = moisture


class PumpControlOutput(int, Enum):
    NONE = 0
    SHORT = 1
    MEDIUM = 2
    LONG = 3


class PumpPack:
    long: PumpBonuses
    medium: PumpBonuses
    short: PumpBonuses

    def __init__(self, long: PumpBonuses, medium: PumpBonuses, short: PumpBonuses):
        self.long = long
        self.medium = medium
        self.short = short

    def pack_for(self, output: PumpControlOutput) -> PumpBonuses | None:
        match output:
            case PumpControlOutput.SHORT:
                return self.short
            case PumpControlOutput.MEDIUM:
                return self.medium
            case PumpControlOutput.LONG:
                return self.long
        return None


class DecisionOutput(NamedTuple):
    water_pump: PumpControlOutput
    nutrient_pump: PumpControlOutput
    light_on: bool


class PlantEnvironment:
    # Current temperature, °C
    temperature: float | int = 0
    # Relative humidity, %
    relative_humidity: float | int = 0
    # Current level of nitrogen in the soil, parts per million (ppm)
    nitrogen: float | int = 0
    # Relative moisture % of the soil
    moisture: float | int = 0
    # Current light level in Photosynthetic Photon Flux Density (PPFD), µmol/m²/s.
    light: float | int = 0
    # Current ph level of the soil (0-14)
    ph_level: float | int = 0

    def __repr__(self) -> str:
        return (f"Temperature: {self.temperature:.1f} °C\n"
                f"Humidity: {self.relative_humidity:.0f}%\n"
                f"Light: {self.light:.1f} µmol/m²/s\n"
                f"Moisture: {self.moisture:.0f}%\n"
                f"Nitrogen: {self.nitrogen:.1f} ppm\n"
                f"PH Level: {self.ph_level:.1f}\n")

    def update(self, temperature: float | int | None, humidity: float | int | None, nitrogen: float | int | None,
               moisture: float | int | None, light: float | int | None, ph_level: float | int | None):
        if temperature:
            self.temperature = temperature

        if humidity:
            self.relative_humidity = humidity

        if nitrogen:
            self.nitrogen = nitrogen

        if moisture:
            self.moisture = moisture

        if light:
            self.light = light

        if ph_level:
            self.ph_level = ph_level

    def apply_delta(self, temperature_delta: float | int | None, humidity_delta: float | None, nitrogen_delta: float | None,
                    moisture_delta: float | None, light_delta: float | None, ph_delta: float | None):
        if temperature_delta:
            self.temperature += temperature_delta

        if humidity_delta:
            self.relative_humidity += humidity_delta

        if nitrogen_delta:
            self.nitrogen += nitrogen_delta

        if moisture_delta:
            self.moisture += moisture_delta

        if light_delta:
            self.light += light_delta

        if ph_delta:
            self.ph_level += ph_delta

class ActionStrategy:
    """
    A strategy for what control actions should be made based on the plant environment.
    """

    def update(self, environment: PlantEnvironment):
        pass

    def decide(self) -> DecisionOutput:
        pass


class DepletionStrategy:
    """
    A model for how a time step depletes the resources in a plant environment.
    """
    plant: PlantParameters

    def __init__(self, plant: PlantParameters):
        self.plant = plant

    def step(self, environment: PlantEnvironment) -> PlantEnvironment:
        pass


class GrowthStrategy:
    """
    A model for how a decision (water or nutrient pump length, or light level) affects the plant environment.
    """
    plant: PlantParameters

    def __init__(self, plant: PlantParameters):
        self.plant = plant

    def apply_decision(self, decision: DecisionOutput, environment: PlantEnvironment) -> PlantEnvironment:
        pass


class PlantModelTuner:
    light_impact: float = 1
    nitrogen_impact: float = 2
    moisture_impact: float = 2
    vpd_impact: float = 1
    ph_impact: float = 1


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
        self.environment.update(temperature, humidity, nitrogen, moisture, light, ph_level)
        self.action_strategy.update(self.environment)

    def step(self):
        """
        Step the plant model one time step forward.
        :return:
        """
        # Deplete the resources in the environment.
        self.environment = self.depletion_strategy.step(self.environment)

        # Update the growth strategy with our new nitrogen and moisture guesses.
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
        decisions = self.action_strategy.decide()
        # Update the environment with the decisions we just made.
        self.environment = self.growth_strategy.apply_decision(decisions, self.environment)
        return decisions

    def stress(self) -> float:
        """
        A quick and dirty calculation of how stressed out a plant is based on how far out of the normal operating conditions
        the plant is.
        :returns a basic stress indicator for the plant's current health based on the environment
        """
        # Import here since this would pollute the top level imports of this file.
        from greenhouse_lib.model.utility import deviation, percentage_out_of_range, vpd

        light_deviation = abs(
            deviation(percentage_out_of_range(self.environment.light, self.plant.light.min, self.plant.light.max)))
        light_deviation += min(5, (2 * self.environment.light / (self.plant.light.min + self.plant.light.max)) ** -1) if self.environment.moisture > 0 else 5
        
        nitrogen_deviation = abs(deviation(
            percentage_out_of_range(self.environment.nitrogen, self.plant.nitrogen.min, self.plant.nitrogen.max)))
        nitrogen_deviation += min(5, (0.5 * self.environment.nitrogen) ** -1) if self.environment.nitrogen > 0 else 5
        
        moisture_deviation = abs(deviation(
            percentage_out_of_range(self.environment.moisture, self.plant.moisture.min, self.plant.moisture.max)))
        moisture_deviation += min(5, (0.5 * self.environment.moisture) ** -1) if self.environment.moisture > 0 else 5
        # smoothly adds more penalty for nearing zero water

        ph_deviation = abs(
            deviation(percentage_out_of_range(self.environment.ph_level, self.plant.ph.min, self.plant.ph.max)))

        vapor_pressure_deficit = vpd(self.environment.temperature, self.environment.relative_humidity)
        vpd_deviation = abs(
            deviation(percentage_out_of_range(vapor_pressure_deficit, self.plant.vpd.min, self.plant.vpd.max)))

        light_score = self.tuner.light_impact * light_deviation
        nitrogen_score = self.tuner.nitrogen_impact * nitrogen_deviation
        moisture_score = self.tuner.moisture_impact * moisture_deviation
        vpd_score = self.tuner.vpd_impact * vpd_deviation

        return (light_score +
                nitrogen_score +
                moisture_score +
                vpd_score + ph_deviation)
