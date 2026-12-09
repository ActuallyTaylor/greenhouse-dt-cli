import math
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

    def copy(self) -> PlantEnvironment:
        """
        Creates a deep copy of this environment
        """
        new_env = PlantEnvironment()
        new_env.update(
            self.temperature, 
            self.relative_humidity, 
            self.nitrogen, 
            self.moisture, 
            self.light, 
            self.ph_level
        )
        return new_env

    def __repr__(self) -> str:
        return (f"Temperature: {self.temperature:.1f} °C\n"
                f"Humidity: {self.relative_humidity:.0f}%\n"
                f"Light: {self.light:.1f} µmol/m²/s\n"
                f"Moisture: {self.moisture:.0f}%\n"
                f"Nitrogen: {self.nitrogen:.1f} ppm\n"
                f"PH Level: {self.ph_level:.1f}\n")

    def __eq__(self, other) -> bool:
        if type(other) != type(self):
            return False
        if not math.isclose(self.temperature, other.temperature):
            return False
        if not math.isclose(self.relative_humidity, other.relative_humidity):
            return False
        if not math.isclose(self.nitrogen, other.nitrogen):
            return False
        if not math.isclose(self.moisture, other.moisture):
            return False
        if not math.isclose(self.light, other.light):
            return False
        if not math.isclose(self.ph_level, other.ph_level):
            return False
        return True

    def update(self, temperature: float | int | None = None, humidity: float | int | None = None, nitrogen: float | int | None = None,
               moisture: float | int | None = None, light: float | int | None = None, ph_level: float | int | None = None):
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
