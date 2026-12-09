from apiflask import APIBlueprint

from api.api import api_instance
from api.api_only_models import LightSwitchOutput
from greenhouse_lib.models import LightSwitchAsset

light_switch_bp = APIBlueprint('light_switch_api', __name__)

@light_switch_bp.post('/api/actuators/light/on')
@light_switch_bp.output({}, status_code=200)
def turn_light_switch_on():
    """Turn on the lights"""
    api_instance.greenhouse_digital_twin.set_light(True)

@light_switch_bp.post('/api/actuators/light/off')
@light_switch_bp.output({}, status_code=200)
def turn_light_switch_off():
    """Turn off the lights"""
    api_instance.greenhouse_digital_twin.set_light(False)

@light_switch_bp.get('/api/actuators/light')
@light_switch_bp.output(LightSwitchOutput, status_code=200)
def get_light_status():
    """Get the status of the greenhouse's light"""
    return {
        "power_state": api_instance.greenhouse_digital_twin.light_switch.power_state
    }