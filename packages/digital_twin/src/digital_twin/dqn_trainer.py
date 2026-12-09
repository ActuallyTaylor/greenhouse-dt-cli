import math
import random
from collections import deque, namedtuple
from collections.abc import Callable
from datetime import datetime

import matplotlib.pyplot as plt
import torch
from greenhouse_lib.model.action.deep_q import DeepQActionStrategy, make_state_tensor
from greenhouse_lib.model.models import ActionStrategy, PlantEnvironment, PlantModel
from greenhouse_lib.reward_function import consumption_reward as reward_fn
from torch import optim, tensor
from torch.nn import SmoothL1Loss

from digital_twin.driver import plot_sim_stats

device = "cuda" if torch.cuda.is_available() else "cpu"

BATCH_SIZE = 100
GAMMA = 0.99
TAU = 0.1
LEARN_RATE = 1e-4

EVAL_SAMPLES = 5

DEATH_THRESHOLD = 20
 
STARTING_STATS = [
    21,  # temperature
    60,  # humidity
    25,  # nitrogen
    55,  # moisture
    500, # light
    6.2  # pH
]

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
        self.critic_network = DeepQActionStrategy()
        self.critic_network.load_state_dict(action_network.state_dict())
        self.optimizer = optim.AdamW(action_network.parameters(), lr=LEARN_RATE, amsgrad=True)
        self.epsilon = 0
        self.epsilon_scheduler = epsilon_scheduler
        self.temperature = 0
        self.temperature_scheduler = temperature_scheduler

        self.memory: deque[Transition] = deque(maxlen=50000)

    def explore(self, max_len: int = 200, 
                override_epsilon: float | None = None, 
                override_temp: float | None = None, 
                plot_stats: bool = False, 
                print_network_output: bool = False
            ) -> tuple[float, int]:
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
            stress_timeline.append(self.plant.stress() * (100 / DEATH_THRESHOLD))
            choice, choice_index = self.action_network.decide_debug(
                epsilon=self.epsilon if override_epsilon is None else override_epsilon, 
                temperature=self.temperature if override_temp is None else override_temp,
                print_output=print_network_output and n_steps == 1
                )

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

        best = 35

        for i in range(n_episodes):
            episode_reward, episode_length = self.explore(plot_stats=False, print_network_output=i % 100 == 0)

            # if i % 100 == 0:
            #     print(i, round(episode_reward, 2), episode_length)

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
                    next_state_values[non_final_mask] = self.critic_network(non_final_next_states).max(1).values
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
                for k in range(EVAL_SAMPLES):
                    self.plant.update(*STARTING_STATS)
                    r, l = self.explore(override_epsilon=0, override_temp=0)
                    sample_reward += r
                    sample_length += l

                if len(rewards) >= EVAL_SAMPLES and sample_reward / EVAL_SAMPLES > max(rewards[-EVAL_SAMPLES:-1]):
                    # Update the target network if the current policy network outperformed the last 5 iterations
                    target_net_state_dict = self.critic_network.state_dict()
                    policy_net_state_dict = self.action_network.state_dict()
                    for key in policy_net_state_dict:
                        target_net_state_dict[key] = policy_net_state_dict[key]*TAU + target_net_state_dict[key]*(1-TAU)
                    self.critic_network.load_state_dict(target_net_state_dict)

                rewards.append(sample_reward / EVAL_SAMPLES)
                lengths.append(sample_length / EVAL_SAMPLES)

                if rewards[-1] - best > 1:
                    best = rewards[-1]
                    self.save(label=f"e{i}-r{round(best)}")

            if i % 100 == 0:
                print(i, round(rewards[-1], 2), lengths[-1])

        return rewards, lengths

    def save(self, label=None):
        torch.save(self.action_network, f"checkpoints/checkpoint{f"-{label}" if label is not None else ""}.pt")
        torch.save(self.critic_network, f"checkpoints/critic_checkpoint{f"-{label}" if label is not None else ""}.pt")

