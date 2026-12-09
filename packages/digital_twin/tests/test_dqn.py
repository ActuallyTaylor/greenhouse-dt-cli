from datetime import datetime
import unittest

from matplotlib import pyplot as plt

from digital_twin.dqn_trainer import DEATH_THRESHOLD, STARTING_STATS, DQNTrainer, simulate
from digital_twin.driver import plot_sim_stats, setup_plant
from greenhouse_lib.model.action.basic_strategy import BasicActionStrategy
from greenhouse_lib.model.action.deep_q import DeepQActionStrategy
from greenhouse_lib.model.depletion.varied_basic_strategy import VariedDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.model.models import ActionStrategy
from greenhouse_lib.model.plant_model import PlantModel
from greenhouse_lib.reward_function import consumption_reward as reward_fn

from digital_twin.assets import (
    short_nutrient_pump_parameters,
    tomato_parameters,
    water_pump_parameters,
)

class DQNTestCase(unittest.TestCase):

    baseline_plant = setup_plant(BasicActionStrategy(tomato_parameters))

    baseline_reward, baseline_lifetime = simulate(baseline_plant, output_path="baseline_plot.png")

    print(f"Rule-based Baseline:\n  - Reward: {round(baseline_reward)}\n  - Lifetime: {baseline_lifetime}")

    for i in range(0):
        action_dqn = DeepQActionStrategy()
        
        plant = setup_plant(action_dqn)

        trainer = DQNTrainer(
            (0, 0), 
            DEATH_THRESHOLD,
            # epsilon_scheduler=lambda e, i: ((math.cos(i / 100) + 2) / 3) * (0.9995 ** i),
            # temperature_scheduler=lambda t, i: 5 * 0.998 ** i
            epsilon_scheduler=lambda e, i: 0.999 ** i,
            temperature_scheduler=lambda t, i: 5 * (0.9995 ** i)
            )

        trainer.setup(plant)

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