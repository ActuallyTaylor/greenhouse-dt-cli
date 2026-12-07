from apiflask import Schema
from pydantic import BaseModel
from apiflask.fields import Integer, Boolean

from greenhouse_lib.model.models import PumpControlOutput

class DecisionOutput(Schema):
    water_pump_decision: PumpControlOutput
    nitrogen_pump_decision: PumpControlOutput

class DecisionInput(Schema):
    pot = Integer(required=True)
    shelf = Integer(required=True)

class LightSwitchOutput(Schema):
    power_state = Boolean(required=True)