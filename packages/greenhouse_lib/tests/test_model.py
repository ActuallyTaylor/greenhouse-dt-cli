import unittest

from greenhouse_lib.model.action.basic_strategy import BasicActionStrategy
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.growth.basic_strategy import BasicGrowthStrategy
from greenhouse_lib.model.models import PlantParameters, ParameterPack, PumpBonuses, PumpPack, PlantEnvironment
from greenhouse_lib.model.plant_model import PlantModel
import matplotlib.pyplot as plt
from greenhouse_lib.model.utility import vpd, deviation, percentage_out_of_range
from greenhouse_lib.models import PotAsset

# MARK: Plant Definitions
tomato_parameters = PlantParameters(
    # Ideal range for VDP for a tomato: https://vpdcharts.com/ideal-vpd-for-tomatoes/
    vpd=ParameterPack(min=0.8, max=1.2),
    # Ideal range for nitrogen ppm: https://extension.colostate.edu/resource/vegetable-gardening-nitrogen-recommendations/
    nitrogen=ParameterPack(min=15,max=40),
    # Ideal range for tomato soil: https://lawngardenpro.com/how-wet-should-tomato-plant-soil-be/
    moisture=ParameterPack(min=50, max=70),
    # Ideal ph range for tomato soil: https://extension.rutgers.edu/fs678
    ph=ParameterPack(min=6, max=6.5),
    # Idea light range for tomatoes: https://www.thriveagritech.com/blog-posts/tomato-lighting-requirements-greenhouse-dli-ppfd-guide
    light=ParameterPack(min=400,max=600)
)

# How much a single pump effects the environment, based on information in https://hort.cornell.edu/greenhouse/crops/factsheets/FertilizerCalculations.pdf
# The nutrient pump is a 1:200 injector containing 3.79 liters of 150 ppm nitrogen. Pump lengths were derived from a chemical engineer's best guess.
# We are assuming that the plants are potted in 6kg of dry weight soil (1 12 inch pot)
#
# Math:
# 3.79 liters of 150 ppm nitrogen
# 1 ppm ~= 1 mg/l
# 75 ml / 1,000 ml = 0.075 l
# 150 mg/l * 0.075 l = 11.25 mg
#
# To convert back to PPM we need the soil weight (6 kg)
# 11.25 mg / 6 kg =  1.875 mg / kg
# 1 ppm = 1 mg / kg
# 1.875 mg / kg = 1.875 ppm
nutrient_pump_parameters = PumpPack(
    # 250 mL, 6.25 ppm into soil
    long=PumpBonuses(nitrogen=ParameterPack(min=5.25, max=7.25), moisture=ParameterPack(min=3.66, max=4.66)),
    # 125 mL, 3.125 ppm into soil
    medium=PumpBonuses(nitrogen=ParameterPack(min=2.125, max=4.125), moisture=ParameterPack(min=1.58, max=2.58)),
    # 75 mL, 1.875 ppm into soil
    short=PumpBonuses(nitrogen=ParameterPack(min=0.875, max=2.875), moisture=ParameterPack(min=0.75, max=1.5))
)

# Assuming 6kg dry weight of soil (1 12 inch pot)
# 125 ml = 125 g / 6,000 g = 0.02083333333 * 100 = 2.08%
water_pump_parameters = PumpPack(
    # 250 mL, 4.16 %
    long=PumpBonuses(nitrogen=ParameterPack(min=0, max=0), moisture=ParameterPack(min=3.66, max=4.66)),
    # 125 mL, 2.08 %
    medium=PumpBonuses(nitrogen=ParameterPack(min=0, max=0), moisture=ParameterPack(min=1.58, max=2.58)),
    # 75 mL, 1.25 %
    short=PumpBonuses(nitrogen=ParameterPack(min=0, max=0), moisture=ParameterPack(min=0.75, max=1.5))
)

class MyTestCase(unittest.TestCase):
    def test_plant_model(self):
        basic_action_strategy = BasicActionStrategy(tomato_parameters)
        basic_growth_strategy = BasicGrowthStrategy(tomato_parameters, water_pump_parameters, nutrient_pump_parameters)
        basic_depletion_strategy = BasicDepletionStrategy(tomato_parameters)

        plant_environment = PlantEnvironment()

        plant_environment.update(21, 60, 30, 60, 500, 6.6)

        local_plant_model = PlantModel(tomato_parameters, basic_action_strategy, basic_growth_strategy,
                                       basic_depletion_strategy, environment=plant_environment)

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

        for i in range(200):
            print(f"=== Time step {i} ===")
            local_plant_model.step()
            decision = local_plant_model.decide()
            stress = local_plant_model.stress()
            print(f"Decision: {decision}")
            print(f"Plant Stress: {stress}")
            print(f"== Environment ==:\n{local_plant_model.environment}")

            # Collect data for graphing
            time_steps.append(i)
            stresses.append(stress)

            env = local_plant_model.environment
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


if __name__ == '__main__':
    unittest.main()
