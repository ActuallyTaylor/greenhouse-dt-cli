from collections import namedtuple, deque
from typing import Callable
import random
import math

from greenhouse_lib.model.action.basic_strategy import BasicActionStrategy
import torch
from torch import optim, tensor
from torch.nn import SmoothL1Loss
from datetime import datetime

from greenhouse_lib.model.models import ActionStrategy, PlantModel, PlantEnvironment
from greenhouse_lib.model.action.deep_q import DeepQActionStrategy, make_state_tensor
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.reward_function import consumption_reward as reward_fn
from digital_twin.assets import tomato_parameters, water_pump_parameters, nutrient_pump_parameters, short_nutrient_pump_parameters
from digital_twin.driver import plot_sim_stats

import matplotlib.pyplot as plt

device = "cuda" if torch.cuda.is_available() else "cpu"

BATCH_SIZE = 100
GAMMA = 0.99
TAU = 0.1
LEARN_RATE = 1e-2

EVAL_SAMPLES = 5

Transition = namedtuple('Transition',('state', 'action', 'next_state', 'reward'))

class DQNTrainer:
    def __init__(self, 
                 plant: PlantModel, 
                 action_network: DeepQActionStrategy, 
                 stress_threshold: float = 20,
                 epsilon_scheduler: Callable[[float, int], float] = lambda e, i: e, 
                 temperature_scheduler: Callable[[float, int], float] = lambda t, i: t,
                 ):
        self.plant = plant
        self.action_network = action_network
        self.action_network.to(device)
        self.stress_threshold = stress_threshold
        self.error_network = DeepQActionStrategy()
        self.error_network.load_state_dict(action_network.state_dict())
        self.optimizer = optim.AdamW(action_network.parameters(), lr=LEARN_RATE, amsgrad=True)
        self.epsilon = 0
        self.epsilon_scheduler = epsilon_scheduler
        self.temperature = 0
        self.temperature_scheduler = temperature_scheduler

        self.memory: deque[Transition] = deque(maxlen=10000)

    def explore(self, max_len: int = 200, plot_stats: bool = False) -> tuple[float, int]:
        n_steps = 0
        
        state = self.plant.environment
        start_state = PlantEnvironment()
        start_state.update(
            state.temperature, 
            state.relative_humidity, 
            state.nitrogen, 
            state.moisture, 
            state.light, 
            state.ph_level
        )

        stress_timeline = []
        water_actions = []
        nutrient_actions = []
        rewards = []

        stress = self.plant.stress()
        total_reward = 0.0
        episode_ended = False
        while not episode_ended and n_steps < max_len:
            n_steps += 1
            stress_timeline.append(self.plant.stress() * 5)

            choice, choice_index = self.action_network.decide_debug(epsilon=self.epsilon, temperature=self.temperature)

            # water_actions.append(choice.water_pump.value * 10)
            # nutrient_actions.append(choice.nutrient_pump.value * 10)

            next_state = self.plant.growth_strategy.apply_decision(choice, self.plant.environment)
            self.plant.step()
            
            water_actions.append(self.plant.environment.moisture)
            nutrient_actions.append(self.plant.environment.nitrogen)

            next_state = self.plant.environment

            new_stress = self.plant.stress()

            if new_stress > self.stress_threshold: # plant dies
                reward = -100
                next_state = None
                episode_ended = True
            else:
                # reward = reward_fn(stress, new_stress)
                reward = reward_fn(stress, new_stress, choice.water_pump.value, choice.nutrient_pump.value)
            stress = new_stress

            rewards.append(reward)

            self.memory.append(Transition(
                make_state_tensor(state), 
                tensor([choice_index]), 
                make_state_tensor(next_state) if next_state is not None else None, 
                tensor(reward)
            ))
            state = next_state if next_state is not None else state

            total_reward += reward

        if plot_stats:
            plot_sim_stats(water_actions, nutrient_actions, stress_timeline, rewards)

        self.plant.environment.update(
            start_state.temperature, 
            start_state.relative_humidity, 
            start_state.nitrogen, 
            start_state.moisture, 
            start_state.light, 
            start_state.ph_level
        )
        return total_reward, n_steps

    def train(self, n_episodes: int = 100, epsilon_start = 1, temperature_start = 10):
        self.epsilon = epsilon_start
        self.temperature = temperature_start
        gamma = 0.5
        rewards = []
        lengths = []


        for i in range(n_episodes):
            episode_reward, episode_length = self.explore(plot_stats=i % 250 == 0)

            if i % 100 == 0:
                print(i, round(episode_reward, 2), episode_length)

            if len(self.memory) < BATCH_SIZE:
                print("insufficient memory! no training yet")
                continue

            for j in range(10):

                transitions = random.sample(self.memory, BATCH_SIZE)

                batch = Transition(*zip(*transitions))

                # Compute a mask of non-final states and stack the batch elements
                # (a final state would've been the one after which simulation ended)
                non_final_mask = torch.tensor(tuple(map(lambda s: s is not None,
                                                    batch.next_state)), device=device, dtype=torch.bool)
                non_final_next_states = torch.stack([s for s in batch.next_state
                                                            if s is not None])
                
                state_batch = torch.stack(batch.state)
                action_batch = torch.stack(batch.action)
                reward_batch = torch.stack(batch.reward)

                # Compute Q(s_t, a) - the model computes Q(s_t), then we select the
                # columns of actions taken. These are the actions which would've been taken
                # for each batch state according to policy_net
                state_action_values = self.action_network(state_batch).gather(1, action_batch)

                # Compute V(s_{t+1}) for all next states.
                # Expected values of actions for non_final_next_states are computed based
                # on the "older" target_net; selecting their best reward with max(1).values
                # This is merged based on the mask, such that we'll have either the expected
                # state value or 0 in case the state was final.
                next_state_values = torch.zeros(BATCH_SIZE, device=device)
                with torch.no_grad():
                    next_state_values[non_final_mask] = self.error_network(non_final_next_states).max(1).values
                # Compute the expected Q values
                expected_state_action_values = (next_state_values * gamma) + reward_batch

                gamma = min(GAMMA, gamma + 0.01)

                # Compute Huber loss
                criterion = SmoothL1Loss()
                loss = criterion(state_action_values, expected_state_action_values.unsqueeze(1))
                
                # Optimize the model
                self.optimizer.zero_grad()
                loss.backward()
                # In-place gradient clipping
                torch.nn.utils.clip_grad_value_(self.action_network.parameters(), 100)
                self.optimizer.step()

                self.epsilon = self.epsilon_scheduler(self.epsilon, i)
                self.temperature = self.temperature_scheduler(self.temperature, i)


            with torch.no_grad():
                sample_reward = 0
                sample_length = 0
                for _ in range(EVAL_SAMPLES):
                    r, l = self.explore()
                    sample_reward += r
                    sample_length += l

                if len(rewards) >= EVAL_SAMPLES and sample_reward / EVAL_SAMPLES > max(rewards[-EVAL_SAMPLES:-1]):
                    # update the target network if the current policy network outperformed the last 5 iterations
                    target_net_state_dict = self.error_network.state_dict()
                    policy_net_state_dict = self.action_network.state_dict()
                    for key in policy_net_state_dict:
                        target_net_state_dict[key] = policy_net_state_dict[key]*TAU + target_net_state_dict[key]*(1-TAU)
                    self.error_network.load_state_dict(target_net_state_dict)

                rewards.append(sample_reward / EVAL_SAMPLES)
                lengths.append(sample_length / EVAL_SAMPLES)

            # if i % 100 == 0:
            #     print(i, round(rewards[-1], 2), lengths[-1])

        return rewards, lengths

    def save(self, iteration=None):
        torch.save(self.action_network, f"checkpoint{f"-{iteration}" if iteration is not None else ""}.pt")

def setup_plant(action_strategy: ActionStrategy) -> PlantModel:
    plant = PlantModel(
        plant=tomato_parameters, 
        action_strategy=action_strategy, 
        depletion_strategy=BasicDepletionStrategy(
            tomato_parameters),
        growth_strategy=BasicGrowthStrategy(
            tomato_parameters, 
            water_pump_parameters, 
            short_nutrient_pump_parameters) 
    )

    plant.update(
        temperature=21, 
        humidity=1, 
        moisture=55, 
        nitrogen=25, 
        light=500, 
        ph_level=6.2
    )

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

        stress.append(old_stress * 5)
        water.append(plant.environment.moisture)
        nitrogen.append(plant.environment.nitrogen)

        decision = plant.decide()

        # water.append(decision.water_pump.value * 10)
        # nitrogen.append(decision.nutrient_pump.value * 10)

        plant.step()

        next_stress = plant.stress()

        if next_stress < 20:
            reward = reward_fn(old_stress, next_stress, decision.water_pump.value, decision.nutrient_pump.value)
            # reward = reward_fn(old_stress, next_stress, 0, 0)
            rewards.append(reward)
            total_reward += reward
        else:
            rewards.append(-100)
            total_reward += -100
            break

        old_stress = next_stress

    plot_sim_stats(water, nitrogen, stress, rewards, output_path)
    return total_reward, step

def main():

    # baseline_plant = setup_plant(BasicActionStrategy(tomato_parameters))

    # baseline_reward, baseline_lifetime = simulate(baseline_plant, output_path="baseline_plot.png")

    # print(f"Rule-based Baseline:\n  - Reward: {baseline_reward}\n  - Lifetime: {baseline_lifetime}")

    action_dqn = DeepQActionStrategy()
    
    plant = setup_plant(action_dqn)

    trainer = DQNTrainer(
        plant, 
        action_dqn, 
        20,
        epsilon_scheduler=lambda e, i: ((math.cos(i / 225) + 2) / 3) * (0.9995 ** i),
        temperature_scheduler=lambda t, i: max(1, 10 * 0.9995 ** i)
        )

    rewards, lengths = trainer.train(n_episodes=5000)

    trainer.save(5000)

    plt.xlabel("Episode")
    plt.ylabel("Reward")
    plt.plot(rewards)
    plt.plot(lengths)
    plt.savefig(f"progress/progress{round(datetime.now().timestamp())}.png")

if __name__ == "__main__":
    main()
