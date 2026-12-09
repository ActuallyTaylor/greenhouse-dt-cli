from datetime import datetime
import unittest

from matplotlib import pyplot as plt

from digital_twin.dqn_trainer import DEATH_THRESHOLD, STARTING_STATS, DQNTrainer
from digital_twin.driver import plot_sim_stats
from greenhouse_lib.model.action.basic_strategy import BasicActionStrategy
from greenhouse_lib.model.action.deep_q import DeepQActionStrategy
from greenhouse_lib.model.depletion.varied_basic_strategy import VariedDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.model.models import ActionStrategy, PlantModel
from greenhouse_lib.reward_function import consumption_reward as reward_fn

from digital_twin.assets import (
    short_nutrient_pump_parameters,
    tomato_parameters,
    water_pump_parameters,
)

def setup_plant(action_strategy: ActionStrategy) -> PlantModel:
    plant = PlantModel(
        plant=tomato_parameters, 
        action_strategy=action_strategy, 
        # depletion_strategy=BasicDepletionStrategy(
        #     tomato_parameters),
        depletion_strategy=VariedDepletionStrategy(
            tomato_parameters
        ),
        growth_strategy=BasicGrowthStrategy(
            tomato_parameters, 
            water_pump_parameters, 
            short_nutrient_pump_parameters) 
    )

    plant.update(*STARTING_STATS)

    return plant

def simulate(plant: PlantModel, n_steps: int = 200, output_path = None) -> tuple[float, int]:
    rewards = []
    stress = []
    water = []
    nitrogen = []
    total_reward = 0
    step = 0
    old_stress = plant.stress()

    while step < n_steps:
        step += 1

        stress.append(old_stress * (100 / DEATH_THRESHOLD))
        water.append(plant.environment.moisture)
        nitrogen.append(plant.environment.nitrogen)

        decision = plant.decide()

        # water.append(decision.water_pump.value * 10)
        # nitrogen.append(decision.nutrient_pump.value * 10)

        plant.step()

        next_stress = plant.stress()

        if next_stress < DEATH_THRESHOLD:
            reward = reward_fn(old_stress, next_stress, decision.water_pump.value, decision.nutrient_pump.value)
            # reward = reward_fn(old_stress, next_stress, 0, 0)
            rewards.append(reward)
            total_reward += reward
        else:
            rewards.append(-100)
            total_reward += -100
            break

        old_stress = next_stress

    if output_path is not None:
        plot_sim_stats(water, nitrogen, stress, rewards, output_path)
    return total_reward, step

class DQNTestCase(unittest.TestCase):

    baseline_plant = setup_plant(BasicActionStrategy(tomato_parameters))

    baseline_reward, baseline_lifetime = simulate(baseline_plant, output_path="baseline_plot.png")

    print(f"Rule-based Baseline:\n  - Reward: {round(baseline_reward)}\n  - Lifetime: {baseline_lifetime}")

    for i in range(0):
        action_dqn = DeepQActionStrategy()
        
        plant = setup_plant(action_dqn)

        trainer = DQNTrainer(
            plant, 
            action_dqn, 
            DEATH_THRESHOLD,
            # epsilon_scheduler=lambda e, i: ((math.cos(i / 100) + 2) / 3) * (0.9995 ** i),
            # temperature_scheduler=lambda t, i: 5 * 0.998 ** i
            epsilon_scheduler=lambda e, i: 0.999 ** i,
            temperature_scheduler=lambda t, i: 5 * (0.9995 ** i)
            )

        episodes = 2000

        rewards, lengths = trainer.train(n_episodes=episodes)

        trainer.save(episodes)

        plt.xlabel("Episode")
        plt.ylabel("Reward")
        plt.plot(rewards)
        plt.plot(lengths)
        plt.savefig(f"progress/progress_{i}_{round(datetime.now().timestamp())}.png")

if __name__ == "__main__":
    unittest.main()