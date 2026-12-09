from digital_twin.dqn_trainer import STARTING_STATS
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.depletion.depletion_teacher import DepletionTeacher
from greenhouse_lib.model.depletion.varied_basic_strategy import VariedDepletionStrategy
from greenhouse_lib.model.models import PlantEnvironment
from greenhouse_lib.simulation_parameters import tomato_parameters

import random
import matplotlib.pyplot as plt

def main():
    environment = PlantEnvironment()
    environment.update(*STARTING_STATS)

    teacher = DepletionTeacher(tomato_parameters)

    baseline_depleter = BasicDepletionStrategy(tomato_parameters)
    random_depleter = VariedDepletionStrategy(tomato_parameters, base_moisture_loss=0.55, base_nitrogen_loss=0.25)
    for _ in range(20):
        stats = STARTING_STATS
        for i in range(len(stats)):
            stats[i] += random.normalvariate(stats[i] * 0.25)
        environment.update(*stats)
        for _ in range(50):
            next_env = random_depleter.step(environment)
            teacher.remember(environment, next_env)

    for _ in range(5):
        stats = STARTING_STATS
        for i in range(len(stats)):
            stats[i] += random.normalvariate(stats[i] * 0.25)
        environment.update(*stats)
        for _ in range(50):
            next_env = random_depleter.step(environment)
            teacher.remember(environment, next_env, True)

    baseline_error = teacher.eval(model=baseline_depleter)
    untrained_error = teacher.eval()

    results = teacher.train()

    trained_error = teacher.eval()

    print(f"Baseline: {baseline_error}\nUntrained: {untrained_error}\nTrained: {trained_error}")

    plt.plot(results)
    plt.show()

if __name__ == "__main__":
    main()
    