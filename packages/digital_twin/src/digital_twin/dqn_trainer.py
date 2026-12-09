import math
import random
from copy import deepcopy
from collections.abc import Callable

import torch
from greenhouse_lib.model.action.deep_q import DeepQActionStrategy, make_state_tensor
from greenhouse_lib.model.models import ActionStrategy, PlantEnvironment
from greenhouse_lib.model.plant_model import PlantModel
from greenhouse_lib.reward_function import consumption_reward as reward_fn
from torch import optim, tensor
from torch.nn import SmoothL1Loss

from digital_twin.driver import plot_sim_stats

from digital_twin.assets import (
    STARTING_STATS, 
    DEATH_THRESHOLD,
    varying_stats
)
from greenhouse_lib.training_memory import TrainingMemory, Transition

device = "cuda" if torch.cuda.is_available() else "cpu"

BATCH_SIZE = 100
GAMMA = 0.99
TAU = 0.1
LEARN_RATE = 1e-4

EVAL_SAMPLES = 5


class DQNTrainer:
    def __init__(self, 
                 pot_position: tuple[int, int],
                 stress_threshold: float = 20,
                 epsilon_scheduler: Callable[[float, int], float] = lambda e, i: e, 
                 temperature_scheduler: Callable[[float, int], float] = lambda t, i: t,
                 ):
        self.position: tuple = pot_position
        self.plant = None
        self.action_network = DeepQActionStrategy()
        self.stress_threshold = stress_threshold
        self.critic_network = DeepQActionStrategy()
        self.critic_network.load_state_dict(self.action_network.state_dict())
        self.optimizer = optim.AdamW(self.action_network.parameters(), lr=LEARN_RATE, amsgrad=True)
        self.epsilon = 0
        self.epsilon_scheduler = epsilon_scheduler
        self.temperature = 0
        self.temperature_scheduler = temperature_scheduler

        self.memory = TrainingMemory()
        self.baseline_stats = []
        self.baseline_reward = 0

        self.best = 0

    def setup(self, plant: PlantModel):
        depletion = deepcopy(plant.depletion_strategy)

        baseline_plant = PlantModel(
            plant=plant.plant, 
            action_strategy=plant.action_strategy, 
            growth_strategy=plant.growth_strategy,
            depletion_strategy=depletion
        )

        self.baseline_reward = 0
        for _ in range(EVAL_SAMPLES):
            stats = varying_stats()
            self.baseline_stats.append(stats)
            initial_env = PlantEnvironment()
            initial_env.update(*stats)
            r, l = simulate(baseline_plant, initial_env=initial_env)
            self.baseline_reward += r

        self.plant = PlantModel(
            plant=plant.plant, 
            action_strategy=self.action_network, 
            growth_strategy=plant.growth_strategy,
            depletion_strategy=depletion
        )

    def explore(self, max_len: int = 200, 
                override_epsilon: float | None = None, 
                override_temp: float | None = None, 
                plot_stats: bool = False, 
                print_network_output: bool = False
            ) -> tuple[float, int]:
        if self.plant == None:
            raise Exception("Call setup() on this DQNTrainer first!")
        
        n_steps = 0
        
        state = self.plant.environment.copy()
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
        if self.plant == None:
            raise Exception("Call setup() on this DQNTrainer first!")
        self.epsilon = epsilon_start
        self.temperature = temperature_start
        gamma = 0.5
        rewards = []
        lengths = []

        self.best = 35

        for i in range(n_episodes):
            episode_reward, episode_length = self.explore(plot_stats=False, print_network_output=i % 100 == 0)

            if len(self.memory) < BATCH_SIZE:
                print("insufficient memory! no training yet")
                continue

            for j in range(10):

                transitions = self.memory.sample(BATCH_SIZE)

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
                # sample_reward = 0
                # sample_length = 0
                # for k in range(EVAL_SAMPLES):
                #     self.plant.update(*STARTING_STATS)
                #     r, l = self.explore(override_epsilon=0, override_temp=0)
                #     sample_reward += r
                #     sample_length += l

                # if len(rewards) >= EVAL_SAMPLES and sample_reward / EVAL_SAMPLES > max(rewards[-EVAL_SAMPLES:-1]):
                #     # Update the target network if the current policy network outperformed the last 5 iterations
                #     target_net_state_dict = self.critic_network.state_dict()
                #     policy_net_state_dict = self.action_network.state_dict()
                #     for key in policy_net_state_dict:
                #         target_net_state_dict[key] = policy_net_state_dict[key]*TAU + target_net_state_dict[key]*(1-TAU)
                #     self.critic_network.load_state_dict(target_net_state_dict)

                # rewards.append(sample_reward / EVAL_SAMPLES)
                # lengths.append(sample_length / EVAL_SAMPLES)

                # if rewards[-1] - self.best > 1:
                #     self.best = rewards[-1]
                #     self.save(label=f"{self.position[0]-self.position[1]}")

                sample_reward = 0
                sample_length = 0

                for stats in self.baseline_stats:
                    initial_env = PlantEnvironment()
                    initial_env.update(*stats)
                    r, l = simulate(self.plant, initial_env=initial_env)
                    sample_reward += r
                    sample_length += l

                rewards.append(sample_reward)
                lengths.append(sample_length)

                if sample_reward > self.best:
                    self.best = sample_reward
                    self.save(label=f"{self.position[0]-self.position[1]}")

            # if i % 100 == 0:
            #     print(i, round(rewards[-1], 2), lengths[-1])

        return rewards, lengths

    def save(self, label=None):
        torch.save(self.action_network, f"checkpoints/checkpoint{f"-{label}" if label is not None else ""}.pt")
        torch.save(self.critic_network, f"checkpoints/critic_checkpoint{f"-{label}" if label is not None else ""}.pt")

    def train_and_compare(self, plant_model: PlantModel) -> bool:
        self.setup(plant_model)

        self.train(2000)

        # eval_reward = 0
        # for stats in self.baseline_stats:
        #     initial_env = PlantEnvironment()
        #     initial_env.update(*stats)
        #     r, l = simulate(self.plant, initial_env=initial_env)
        #     eval_reward += r

        # if eval_reward > self.baseline_reward:
        #     return True

        if self.best > self.baseline_reward:
            return True

        return False
        

def simulate(plant: PlantModel, n_steps: int = 200, model: ActionStrategy | None = None, initial_env: PlantEnvironment | None = None, output_path = None) -> tuple[float, int]:

    if model is not None:
        plant.action_strategy = model
    if initial_env is not None:
        plant.update_env(initial_env)
    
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
