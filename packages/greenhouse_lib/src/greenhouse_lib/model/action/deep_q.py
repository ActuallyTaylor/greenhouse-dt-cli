from greenhouse_lib.model.models import ActionStrategy, DecisionOutput
from greenhouse_lib.model.models import PlantEnvironment, PumpControlOutput
import torch
from torch import float32, nn, Tensor, tensor, argmax, softmax
from torch.nn import Sequential, Linear, ReLU

import random

# The models are too small to justify the transfer overhead
# device = "cuda" if torch.cuda.is_available() else "cpu"
device = "cpu"

def get_action(index: int) -> tuple[PumpControlOutput, PumpControlOutput]:
    """
    Returns the water and nutrient pump actions according to
    the 0-15 index returned by the Deep-Q network
    """
    water_index = index % 4
    nutrient_index = index // 4

    return PumpControlOutput(water_index), PumpControlOutput(nutrient_index)

def make_state_tensor(state: PlantEnvironment) -> Tensor:
    return tensor([
            state.temperature, 
            state.relative_humidity, 
            state.nitrogen, 
            state.moisture, 
            state.light, 
            state.ph_level
        ], dtype=float32, device=device)

class DeepQActionStrategy(ActionStrategy, nn.Module):
    def __init__(self):
        super().__init__()
        # Defines a simple network with the following:
        # 6 input parameters (from PlantEnvironment)
        # 16 output parameters for the intersection of all water and nutrient pump actions
        self.network = Sequential(
            Linear(6, 12), 
            ReLU(), 
            Linear(12, 24), 
            ReLU(), 
            Linear(24, 20), 
            ReLU(), 
            Linear(20, 16)
        )
        self.current_environment = None

    def forward(self, input: Tensor):

        result = self.network.forward(input)
        return result

    def update(self, environment: PlantEnvironment):
        self.current_environment = environment


    def decide(self) -> DecisionOutput:
        return self.decide_debug(epsilon=0, temperature=0)[0]

    def decide_debug(self, epsilon: float = 0, temperature: float = 0, print_output: bool = False) -> tuple[DecisionOutput, int]:
        """
        Used by training to get the network output index
        """
        if self.current_environment == None: 
            print("No environment")
            return DecisionOutput(PumpControlOutput.NONE, PumpControlOutput.NONE, True), 0
        
        input = make_state_tensor(self.current_environment).to(device)
        
        output = self.forward(input)

        if print_output:
            print(output)

        if epsilon > 0 and random.random() < epsilon:
            choice = random.randint(0, 15)
        elif temperature > 0:
            try:
                weights = softmax(output, 0).tolist()
                weights = [w ** (1 / temperature) for w in weights]
                choice = random.choices([i for i in range(16)], weights=weights, k=1)[0]
            except:
                choice = 0
        else:
            choice = int(argmax(output).item())

        water, nutrient = get_action(choice)

        return DecisionOutput(water, nutrient, True), choice
