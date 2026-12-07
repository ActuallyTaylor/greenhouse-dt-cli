from apiflask import APIBlueprint, HTTPError
from api.api import API
from api.api_only_models import DecisionOutput, DecisionInput

decision_bp = APIBlueprint('decision_api', __name__)

@decision_bp.get('/api/decision')
@decision_bp.input(DecisionInput, location='query')
@decision_bp.output(DecisionOutput, status_code=200)
def get_decision_for_pot(query_data: dict):
    """Get the currently available decision for a given pot on a specific shelf"""
    pot = query_data['pot']
    shelf = query_data['shelf']

    if decision := API().greenhouse_digital_twin.available_decisions.get((shelf, pot)):
        return decision

    raise HTTPError(404, message=f'No decision is available for pot {pot} on shelf {shelf}')
