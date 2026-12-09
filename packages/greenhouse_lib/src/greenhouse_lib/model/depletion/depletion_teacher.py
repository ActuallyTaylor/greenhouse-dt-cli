from greenhouse_lib.training_memory import TrainingMemory
from greenhouse_lib.model.action.util import revert_state_tensor
from greenhouse_lib.model.depletion.learning_strategy import LearningDepletionStrategy

from greenhouse_lib.model.models import DepletionStrategy, PlantEnvironment, PlantParameters

class DepletionTeacher():
    def __init__(self, plant: PlantParameters):
        self.training_memory = TrainingMemory(8000)
        self.eval_memory = TrainingMemory(2000)
        self.model = LearningDepletionStrategy(plant)

    def training_size(self) -> int:
        return len(self.training_memory)

    def remember(self, start_env: PlantEnvironment, end_env: PlantEnvironment, ignore_stress: bool = False, eval: bool = False):
        if eval:
            self.eval_memory.remember_transition(
                start_env, (0, 0), end_env, ignore_stress
            )
        else:
            self.training_memory.remember_transition(
                start_env, (0, 0), end_env, ignore_stress
            )

    def train(self, n_epochs: int = 100, batch_size: int = 10, learn_rate: float = 0.0001):
        error = []
        for i in range(n_epochs):
            epoch_error = 0
            pred = self.model.shrink_gradients()
            batch = self.training_memory.sample(batch_size)
            for transition in batch:
                pred = self.model.step(revert_state_tensor(transition.state))
                actual = revert_state_tensor(transition.next_state)

                h2o_error = abs(pred.moisture - actual.moisture)
                n2_error = abs(pred.nitrogen - actual.nitrogen)
                epoch_error += (h2o_error + n2_error) / batch_size

                self.model.backprop(actual)

            self.model.update_weights(learn_rate)
            error.append(epoch_error)

        return error

    def eval(self, transitions: TrainingMemory | None = None, model: DepletionStrategy | None = None):
        if model is None:
            model = self.model
        if transitions is None:
            transitions = self.eval_memory
        total_error = 0
        for transition in transitions.memory:
            pred = model.step(revert_state_tensor(transition.state))
            actual = revert_state_tensor(transition.next_state)

            h2o_error = abs(pred.moisture - actual.moisture) ** 2
            n2_error = abs(pred.nitrogen - actual.nitrogen) ** 2
            total_error += (h2o_error + n2_error) / len(transitions.memory)

        return total_error

