from digital_twin.assets import STARTING_STATS, varying_stats
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.depletion.depletion_teacher import DepletionTeacher
from greenhouse_lib.model.depletion.varied_basic_strategy import VariedDepletionStrategy
from greenhouse_lib.model.models import PlantEnvironment, PlantModelTuner
from greenhouse_lib.model.plant_util import plant_stress
from greenhouse_lib.simulation_parameters import tomato_parameters

import random
import matplotlib.pyplot as plt

def gen_data(teacher: DepletionTeacher, n_transitions: int = 1000, eval: bool = False):
    environment = PlantEnvironment()
    random_depleter = VariedDepletionStrategy(tomato_parameters, base_moisture_loss=0.55, base_nitrogen_loss=0.25)
    while len(teacher.eval_memory) < n_transitions if eval else len(teacher.training_memory) < n_transitions:
        stats = varying_stats()
        environment.update(*stats)
        points_added = 0
        while len(teacher.eval_memory) < n_transitions if eval else len(teacher.training_memory) < n_transitions and points_added < 50:
            next_env = random_depleter.step(environment)
            teacher.remember(environment, next_env, ignore_stress=True, eval=eval)
            if plant_stress(tomato_parameters, next_env, PlantModelTuner()) >= 20:
                break
            points_added += 1

def trial():
    
    teacher = DepletionTeacher(tomato_parameters)

    baseline_depleter = BasicDepletionStrategy(tomato_parameters)

    gen_data(teacher, 8000, eval=False)
    gen_data(teacher, 2000, eval=True)

    baseline_error = teacher.eval(model=baseline_depleter)
    untrained_error = teacher.eval()

    results = teacher.train()

    trained_error = teacher.eval()

    # print(f"Baseline: {baseline_error}\nUntrained: {untrained_error}\nTrained: {trained_error}")
    
    # plt.plot(results)
    # plt.plot([baseline_error]*len(results))
    # plt.plot([untrained_error]*len(results))
    # plt.xlabel("Epochs")
    # plt.ylabel("Error")
    # plt.show()

    return baseline_error, untrained_error, trained_error

def main():
    n_trials = 1000
    total_diff = 0
    n_outperformed = 0
    diffs = []
    for i in range(n_trials):
        b, u, t = trial()
        total_diff += min(t - b, 10)
        diffs.append(min(t - b, 10))
        if t < b:
            n_outperformed += 1
        if i % 100 == 0:
            print(i)

    print(f"Mean relative performance: {round(total_diff / n_trials, 3)}\n{n_outperformed}/{n_trials} trial beat baseline")

    plt.hist(diffs, bins=50)
    plt.xlabel("Approximate difference (lower is better)")
    plt.ylabel("Number of trials")
    plt.grid()
    plt.show()

if __name__ == "__main__":
    main()