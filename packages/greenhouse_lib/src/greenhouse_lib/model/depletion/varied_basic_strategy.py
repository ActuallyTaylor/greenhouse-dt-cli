from greenhouse_lib.model.models import DepletionStrategy, PlantEnvironment, PlantParameters
from greenhouse_lib.model.depletion.basic_strategy import BasicDepletionStrategy
from greenhouse_lib.model.utility import percentage_out_of_range, vpd, deviation
import random


class VariedDepletionStrategy(BasicDepletionStrategy):
    """
    A wrapper for a BasicDepletionStrategy that applies some normal-distributed variation in its behavior
    """
    
    def __init__(self, plant: PlantParameters, base_moisture_loss: float = 0.5, base_nitrogen_loss: float = 0.3, moisture_deviation: float = 0.05, nitrogen_deviation: float = 0.05, overall_deviation: float = 0.05):
        super().__init__(plant, base_moisture_loss, base_nitrogen_loss)
        self.moisture_deviation = moisture_deviation
        self.nitrogen_deviation = nitrogen_deviation
        self.overall_deviation = overall_deviation

    def step(self, environment: PlantEnvironment):
        mean_moisture_loss = self.base_moisture_loss
        mean_nitrogen_loss = self.base_nitrogen_loss

        self.base_moisture_loss = random.normalvariate(mean_moisture_loss, mean_moisture_loss*self.moisture_deviation)
        self.base_nitrogen_loss = random.normalvariate(mean_nitrogen_loss, mean_moisture_loss*self.nitrogen_deviation)

        result = super().step(environment)

        self.base_moisture_loss = mean_moisture_loss
        self.base_nitrogen_loss = mean_nitrogen_loss

        result.moisture = random.normalvariate(result.moisture, self.overall_deviation)
        result.nitrogen = random.normalvariate(result.nitrogen, self.overall_deviation)

        return result
