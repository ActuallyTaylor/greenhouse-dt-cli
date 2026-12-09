from greenhouse_lib.model.models import PlantParameters, PlantEnvironment, PlantModelTuner
from greenhouse_lib.model.utility import deviation, percentage_out_of_range, vpd


def plant_stress(plant: PlantParameters, environment: PlantEnvironment, tuner: PlantModelTuner = PlantModelTuner()) -> float:
    """
    A quick and dirty calculation of how stressed out a plant is based on how far out of the normal operating conditions
    the plant is.
    :returns a basic stress indicator for the plant's current health based on the environment
    """
    # Import here since this would pollute the top level imports of this file.

    light_deviation = abs(
        deviation(percentage_out_of_range(environment.light, plant.light.min, plant.light.max)))
    light_deviation += min(5, (2 * environment.light / (plant.light.min + plant.light.max)) ** -1) if environment.moisture > 0 else 5
    
    nitrogen_deviation = abs(deviation(
        percentage_out_of_range(environment.nitrogen, plant.nitrogen.min, plant.nitrogen.max)))
    nitrogen_deviation += min(5, (0.5 * environment.nitrogen) ** -1) if environment.nitrogen > 0 else 5
    
    moisture_deviation = abs(deviation(
        percentage_out_of_range(environment.moisture, plant.moisture.min, plant.moisture.max)))
    moisture_deviation += min(5, (0.5 * environment.moisture) ** -1) if environment.moisture > 0 else 5
    # smoothly adds more penalty for nearing zero water

    ph_deviation = abs(
        deviation(percentage_out_of_range(environment.ph_level, plant.ph.min, plant.ph.max)))

    vapor_pressure_deficit = vpd(environment.temperature, environment.relative_humidity)
    vpd_deviation = abs(
        deviation(percentage_out_of_range(vapor_pressure_deficit, plant.vpd.min, plant.vpd.max)))

    light_score = tuner.light_impact * light_deviation
    nitrogen_score = tuner.nitrogen_impact * nitrogen_deviation
    moisture_score = tuner.moisture_impact * moisture_deviation
    vpd_score = tuner.vpd_impact * vpd_deviation

    return (light_score +
            nitrogen_score +
            moisture_score +
            vpd_score + ph_deviation)