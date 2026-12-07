from requests import get

from greenhouse_lib.model.models import PumpControlOutput


class APIInterface:

    def __init__(self):
        self.base_url = "http://127.0.0.1:5000/api"

    def get_available_decisions(self, shelf: int, pot: int) -> tuple[PumpControlOutput | None, PumpControlOutput | None]:
        base_url = "http://localhost:5000/api"
        payload = { 'shelf': shelf, 'pot': pot }
        api_url = self.base_url + "/decisions/pumps"
        response = get(api_url, params=payload)

        if response.status_code == 200:
            json = response.json()
            water_pump_control = PumpControlOutput(json["water_pump_decision"]) if "water_pump_decision" in json else None
            nutrient_pump_control = PumpControlOutput(json["nutrient_pump_decision"]) if "nutrient_pump_decision" in json else None

            return water_pump_control, nutrient_pump_control
        else:
            return None, None

    def get_light_status(self) -> bool | None:
        api_url = self.base_url + "/actuators/light"
        response = get(api_url)

        if response.status_code == 200:
            json = response.json()
            light_status = json["power_state"] if "power_state" in json else None

            return light_status
        else:
            return None
