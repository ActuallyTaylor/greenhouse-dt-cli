from datetime import datetime

from greenhouse_lib.model.utility import vpd, deviation, percentage_out_of_range
from greenhouse_lib.model.models import ActionStrategy, PlantEnvironment
from greenhouse_lib.model.plant_model import PlantModel
from greenhouse_lib.model.action.deep_q import DeepQActionStrategy, make_state_tensor
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.reward_function import consumption_reward as reward_fn
from greenhouse_lib.simulation_parameters import tomato_parameters, water_pump_parameters, nutrient_pump_parameters

import matplotlib.pyplot as plt

def plot_sim_stats(water, nutrient, stress, rewards, filepath = None):
    plt.plot(water)
    plt.plot(nutrient)
    plt.plot(stress)
    plt.plot(rewards)
    plt.grid(True)
    plt.savefig(f"progress/trajectory_{round(datetime.now().timestamp())}.png" if filepath is None else filepath)
    plt.clf()

def setup_plant(action_strategy: ActionStrategy) -> PlantModel:
    plant = PlantModel(
        plant=tomato_parameters, 
        action_strategy=action_strategy, 
        depletion_strategy=BasicDepletionStrategy(
            tomato_parameters),
        growth_strategy=BasicGrowthStrategy(
            tomato_parameters, 
            water_pump_parameters, 
            nutrient_pump_parameters) 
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

def simulate_and_show(plant: PlantModel, n_steps: int = 200):
    # Data collection for graphing
    time_steps = []
    stresses = []
    temperatures = []
    nitrogens = []
    moistures = []
    lights = []
    phs = []

    vpds = []
    humiditys = []

    for i in range(n_steps):
        print(f"=== Time step {i} ===")
        plant.step()
        decision = plant.decide()
        stress = plant.stress()
        print(f"Decision: {decision}")
        print(f"Plant Stress: {stress}")
        print(f"== Environment ==:\n{plant.environment}")

        # Collect data for graphing
        time_steps.append(i)
        stresses.append(stress)

        env = plant.environment
        temperatures.append(env.temperature)
        nitrogens.append(env.nitrogen)
        moistures.append(env.moisture)
        lights.append(env.light)
        phs.append(env.ph_level)

        vpds.append(vpd(env.temperature, env.relative_humidity))
        humiditys.append(env.relative_humidity)
    
    # Create visualization
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
    fig.suptitle('Greenhouse Plant Simulation Results', fontsize=16)
    
    # Plot stress
    ax1.plot(time_steps, stresses, 'red', linewidth=2)
    ax1.set_xlabel('Time Step')
    ax1.set_ylabel('Stress')
    ax1.set_title('Plant Stress Over Time')

    ax1.grid(True, alpha=0.3)

    # Plot Light Level
    ax2.plot(time_steps, lights, 'orange', linewidth=2)
    ax2.set_xlabel('Time Step')
    ax2.set_ylabel('Light')
    ax2.set_title('Light Levels Over Time')
    ax2.grid(True, alpha=0.3)
    ax2.axhline(y=tomato_parameters.light.min, color='green', linestyle='--', linewidth=1.5, label='Upper Limit')
    ax2.axhline(y=tomato_parameters.light.max, color='green', linestyle='--', linewidth=1.5, label='Lower Limit')

    # Plot nitrogen
    ax3.plot(time_steps, nitrogens, 'purple', linewidth=2)
    ax3.set_xlabel('Time Step')
    ax3.set_ylabel('Nitrogen')
    ax3.set_title('Nitrogen Levels Over Time')
    ax3.grid(True, alpha=0.3)
    ax3.axhline(y=tomato_parameters.nitrogen.min, color='green', linestyle='--', linewidth=1.5, label='Upper Limit')
    ax3.axhline(y=tomato_parameters.nitrogen.max, color='green', linestyle='--', linewidth=1.5, label='Lower Limit')

    # Plot moisture
    ax4.plot(time_steps, moistures, 'blue', linewidth=2)
    ax4.set_xlabel('Time Step')
    ax4.set_ylabel('Moisture')
    ax4.set_title('Moisture Levels Over Time')
    ax4.grid(True, alpha=0.3)
    ax4.axhline(y=tomato_parameters.moisture.min, color='green', linestyle='--', linewidth=1.5, label='Upper Limit')
    ax4.axhline(y=tomato_parameters.moisture.max, color='green', linestyle='--', linewidth=1.5, label='Lower Limit')

    plt.tight_layout()
    plt.show()
    
    # Additional plots for light and pH
    fig2, ((ax5, ax6), (ax7, ax8)) = plt.subplots(2, 2, figsize=(15, 5))
    fig2.suptitle('Static Parameters', fontsize=16)

    # Plot temperature
    ax5.plot(time_steps, temperatures, 'orange', linewidth=2)
    ax5.set_xlabel('Time Step')
    ax5.set_ylabel('Temperature')
    ax5.set_title('Temperature Over Time')
    ax5.grid(True, alpha=0.3)

    ax6.plot(time_steps, phs, 'red', linewidth=2)
    ax6.set_xlabel('Time Step')
    ax6.set_ylabel('pH')
    ax6.set_title('pH Levels Over Time')
    ax6.grid(True, alpha=0.3)
    ax6.axhline(y=tomato_parameters.ph.min, color='green', linestyle='--', linewidth=1.5, label='Upper Limit')
    ax6.axhline(y=tomato_parameters.ph.max, color='green', linestyle='--', linewidth=1.5, label='Lower Limit')

    ax7.plot(time_steps, vpds, 'green', linewidth=2)
    ax7.set_xlabel('Time Step')
    ax7.set_ylabel('Vapor Pressure Deficit')
    ax7.set_title('Vapor Pressure Deficit Over Time')
    ax7.grid(True, alpha=0.3)
    ax7.axhline(y=tomato_parameters.vpd.min, color='green', linestyle='--', linewidth=1.5, label='Upper Limit')
    ax7.axhline(y=tomato_parameters.vpd.max, color='green', linestyle='--', linewidth=1.5, label='Lower Limit')

    ax8.plot(time_steps, humiditys, 'purple', linewidth=2)
    ax8.set_xlabel('Time Step')
    ax8.set_ylabel('Relative Humidity %')
    ax8.set_title('Relative Humidity Over Time')
    ax8.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.show()

def simulate(plant: PlantModel, n_steps: int = 200, output_path = None) -> tuple[float, int]:
    rewards = []
    stress = []
    water = []
    nitrogen = []
    total_reward = 0
    step = 0
    while step < n_steps:
        step += 1

        stress.append(plant.stress())
        water.append(plant.environment.moisture)
        nitrogen.append(plant.environment.nitrogen)

        decision = plant.decide()
        plant.step()

        next_stress = plant.stress()

        if next_stress < 20:
            reward = reward_fn(stress[-1], next_stress, decision.water_pump.value, decision.nutrient_pump.value)
            rewards.append(reward)
            total_reward += reward
        else:
            rewards.append(-100)
            total_reward += -100

    plot_sim_stats(water, nitrogen, stress, rewards, output_path)
    return total_reward, step
