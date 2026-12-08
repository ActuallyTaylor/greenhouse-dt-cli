from apiflask import APIBlueprint, HTTPError
from reactivex import catch

from api.api_only_models import DecisionOutput, DecisionInput
from api.api import api_instance

decision_bp = APIBlueprint('decision_api', __name__)

@decision_bp.get('/api/decisions/pumps')
@decision_bp.input(DecisionInput, location='query')
@decision_bp.output(DecisionOutput, status_code=200)
def get_decision_for_pot(query_data: dict):
    """Get the currently available decision for a given pot on a specific shelf"""
    pot = int(query_data['pot'])
    shelf = int(query_data['shelf'])

    # Pop the decision, so multiple calls don't retrieve the same decision. Normally pop will throw an error when a key
    # does not exist, however the available_decisions dictionary has a default value of None set.
    try:
        water, nutrient = api_instance.greenhouse_digital_twin.available_decisions.pop((shelf, pot))

        return {
            "water_pump_decision": water,
            "nutrient_pump_decision": nutrient
        }
    except KeyError:
        raise HTTPError(404, message=f'No decision is available for pot {pot} on shelf {shelf}')
