from torch import float32, Tensor, tensor

from greenhouse_lib.model.models import  PlantEnvironment

from greenhouse_lib.reward_function import consumption_reward as reward_fn

def make_state_tensor(state: PlantEnvironment) -> Tensor:
    return tensor([
            state.temperature, 
            state.relative_humidity, 
            state.nitrogen, 
            state.moisture, 
            state.light, 
            state.ph_level
        ], dtype=float32)

def revert_state_tensor(state: Tensor) -> PlantEnvironment:
    environment = PlantEnvironment()
    environment.update(*state.tolist())
    return environment