import math
import random
from collections import deque, namedtuple
from torch import  tensor

from greenhouse_lib.model.action.util import make_state_tensor
from greenhouse_lib.model.models import DecisionOutput, PlantEnvironment, PlantModelTuner

from greenhouse_lib.model.plant_util import plant_stress as stress
from greenhouse_lib.reward_function import consumption_reward as reward_fn

from digital_twin.assets import (
    STARTING_STATS,
    DEATH_THRESHOLD,
    short_nutrient_pump_parameters,
    tomato_parameters,
    water_pump_parameters,
)

Transition = namedtuple('Transition',('state', 'action', 'next_state', 'reward'))

class TrainingMemory():
    def __init__(self, max_size: int = 50000):
        self.memory: deque[Transition] = deque(maxlen=max_size)

    def append(self, transition: Transition):
        self.memory.append(transition)

    def clear(self):
        self.memory.clear()

    def sample(self, size: int) -> list[Transition]:
        return random.sample(self.memory, size)

    def remember_transition(self, start_state: PlantEnvironment, decision: DecisionOutput | tuple[int, int], end_state: PlantEnvironment, ignore_stress: bool = False):
        
        start_stress = stress(tomato_parameters, start_state, PlantModelTuner())

        end_stress = stress(tomato_parameters, end_state, PlantModelTuner())

        if type(decision) == DecisionOutput:
            reward = reward_fn(start_stress, end_stress, decision.water_pump.value, decision.nutrient_pump.value)
            decision_index = decision.water_pump.value + (4 * decision.nutrient_pump.value)
        else:
            reward = reward_fn(start_stress, end_stress, decision[0], decision[1])
            decision_index = decision[0] + (4 * decision[1])

        self.memory.append(Transition(
            make_state_tensor(start_state), 
            tensor(decision_index), 
            make_state_tensor(end_state) if ignore_stress or end_stress < DEATH_THRESHOLD else None, 
            tensor(reward)
        ))

    def __len__(self) -> int:
        return len(self.memory)
    
