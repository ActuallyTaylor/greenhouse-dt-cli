from apiflask import Schema
from pydantic import BaseModel
from apiflask.fields import Integer, Boolean, Enum

from greenhouse_lib.model.models import PumpControlOutput

class DecisionOutput(Schema):
    water_pump_decision = Enum[PumpControlOutput](PumpControlOutput, required=True, by_value=True)
    nutrient_pump_decision = Enum[PumpControlOutput](PumpControlOutput, required=True, by_value=True)

class DecisionInput(Schema):
    pot = Integer(required=True)
    shelf = Integer(required=True)

class LightSwitchOutput(Schema):
    power_state = Boolean(required=True)