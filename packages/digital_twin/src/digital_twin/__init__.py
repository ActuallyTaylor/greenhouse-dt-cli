
from greenhouse_lib.model.action.basic_strategy import BasicActionStrategy
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.model.models import PlantEnvironment, PlantModel
import matplotlib.pyplot as plt
from greenhouse_lib.model.utility import vpd, deviation, percentage_out_of_range

from digital_twin.assets import tomato_parameters, water_pump_parameters, nutrient_pump_parameters
from digital_twin.dqn_trainer import main as run_training



def main():
    # basic_action_strategy = BasicActionStrategy(tomato_parameters)
    # basic_growth_strategy = BasicGrowthStrategy(tomato_parameters, water_pump_parameters, nutrient_pump_parameters)
    # basic_depletion_strategy = BasicDepletionStrategy(tomato_parameters)

    # plant_environment = PlantEnvironment()

    # plant_environment.update(21, 60, 30, 60, 500, 6.6)

    # plant_model = PlantModel(tomato_parameters, basic_action_strategy, basic_growth_strategy, basic_depletion_strategy, environment=plant_environment)

    run_training()

if __name__ == "__main__":
    # main()
    run_training()