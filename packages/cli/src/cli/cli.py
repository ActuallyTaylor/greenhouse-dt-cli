import sys

from asciimatics.exceptions import ResizeScreenError
from asciimatics.screen import Screen

from cli.cli_state import CLIState
from cli.ui_components import GreenhouseScene
from greenhouse_lib.model.action.basic_strategy import BasicActionStrategy
from greenhouse_lib.model.depletion.varied_basic_strategy import VariedDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.simulation_parameters import tomato_parameters, water_pump_parameters, nutrient_pump_parameters

from greenhouse_lib.model.models import PlantEnvironment
from greenhouse_lib.model.plant_model import PlantModel

def greenhouse(screen: Screen):
    basic_action_strategy = BasicActionStrategy(tomato_parameters)
    basic_growth_strategy = BasicGrowthStrategy(tomato_parameters, water_pump_parameters, nutrient_pump_parameters)
    basic_depletion_strategy = VariedDepletionStrategy(tomato_parameters)

    plant_environment = PlantEnvironment()
    plant_environment.update(21, 60, 30, 60, 500, 6.6)

    local_plant_model = PlantModel(tomato_parameters, basic_action_strategy, basic_growth_strategy, basic_depletion_strategy, environment=plant_environment)

    state = CLIState(
        shelf_id=int(sys.argv[1]), 
        pot_id=int(sys.argv[2]),
        plant_model=local_plant_model
    )

    scene = GreenhouseScene(screen, state)

    screen.play([scene], stop_on_resize=True, allow_int=True)

def main() -> None:
    while True:
        try:
            Screen.wrapper(greenhouse)
            sys.exit(0)
        except ResizeScreenError:
            pass

if __name__ == "__main__":
    main()
