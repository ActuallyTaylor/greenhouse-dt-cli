from greenhouse_lib.model.models import DepletionStrategy, PlantEnvironment, PlantParameters
from greenhouse_lib.model.utility import percentage_out_of_range, vpd, deviation


class LearningDepletionStrategy(DepletionStrategy):
    # Stores network parameters, as well as memory of last forward pass for backpropagation
    moisture = 0
    nitrogen = 0

    base_moisture_loss = 0.5  # % per step
    _g_base_moisture_loss = 0
    base_nitrogen_loss = 0.2  # ppm per step
    _g_base_nitrogen_loss = 0

    weight_vapor = 1.0
    _g_weight_vapor = 0
    bias_vapor = 1.0
    _g_bias_vapor = 0

    weight_light_h2o = 1.0
    _g_weight_light_h2o = 0
    bias_light_h2o = 1.0
    _g_bias_light_h2o = 0

    weight_moisture_h2o_1 = 0.5
    _g_weight_moisture_h2o_1 = 0
    weight_moisture_h2o_2 = 2.0
    _g_weight_moisture_h2o_2 = 0
    weight_moisture_h2o_3 = 2.0
    _g_weight_moisture_h2o_3 = 0
    bias_moisture_h2o = 1.0
    _g_bias_moisture_h2o = 0
    
    weight_nitrogen_h2o = -0.3
    _g_weight_nitrogen_h2o = 0
    bias_nitrogen_h2o = 1.0
    _g_bias_nitrogen_h2o = 0
    
    __wf1 = 0
    __wf2 = 0
    __wf3 = 0
    __wf4 = 0
    __wf5 = 0
    __wf6 = 0
    __wf7 = 0
    __wf8 = 0
    __wf9 = 0

    weight_moisture_n2 = 1.0
    _g_weight_moisture_n2 = 0
    bias_moisture_n2 = 1.0
    _g_bias_moisture_n2 = 0

    weight_light_n2 = 1.0
    _g_weight_light_n2 = 0
    bias_light_n2 = 1.0
    _g_bias_light_n2 = 0

    __nf1 = 0
    __nf2 = 0
    __nf3 = 0


    def __init__(self, plant: PlantParameters, base_moisture_loss: float = 0.5, base_nitrogen_loss: float = 0.2):
        super().__init__(plant)
        self.base_moisture_loss = base_moisture_loss
        self.base_nitrogen_loss = base_nitrogen_loss

    def step(self, environment: PlantEnvironment):
        """
        Combines environmental factors and internal model parameters to predict how much moisture and nitrogen are consumed this step
        Refer to the included network diagrams for more details
        """

        # Make an explicit copy of the environment, python does this automatically, but it is hidden behavior.
        environment = environment

        self.moisture = environment.moisture
        self.nitrogen = environment.nitrogen

        self.light_deviation = deviation(
            percentage_out_of_range(environment.light, self.plant.light.min, self.plant.light.max))
        self.nitrogen_deviation = deviation(
            percentage_out_of_range(environment.nitrogen, self.plant.nitrogen.min, self.plant.nitrogen.max))
        self.moisture_deviation = deviation(
            percentage_out_of_range(environment.moisture, self.plant.moisture.min, self.plant.moisture.max))

        vapor_pressure_deficit = vpd(environment.temperature, environment.relative_humidity)
        self.vpd_deviation = deviation(
            percentage_out_of_range(vapor_pressure_deficit, self.plant.vpd.min, self.plant.vpd.max))

        ### VPD ###
        # A high VPD will lose water quicker. So multiply by 1 + vpd to increase the multiplier. A lower vpd will reduce the water multiple.
        self.__wf1 = (self.bias_vapor + (self.weight_vapor * self.vpd_deviation))
        self.__wf2 = self.base_moisture_loss * self.__wf1

        ### Light ###
        # High light means more photosynthesis, so water and nitrogen deplete quicker. Low light, less depletion.
        self.__wf3 = (self.bias_light_h2o + (self.weight_light_h2o * self.light_deviation))
        self.__wf4 = self.__wf2 * self.__wf3

        self.__nf1 = (self.bias_light_n2 + (self.weight_light_n2 * self.light_deviation))
        self.__nf2 = self.base_nitrogen_loss * self.__nf1

        ### Moisture ###
        self.__wf6 = 1
        self.__wf7 = 1
        self.__wf8 = 1
        if self.moisture_deviation > 0:
            # Waterlogged roots, so they uptake less water and nitrogen leaches out of the soil.
            self.__wf5 = max(0.0, self.bias_moisture_h2o - (self.weight_moisture_h2o_1 * self.moisture_deviation))
            self.__wf6 = self.__wf4 * self.__wf5

            # If there is extra water, it will evaporate out
            self.__wf7 = self.weight_moisture_h2o_2 * self.moisture_deviation
            self.__wf8 = self.__wf6 + self.__wf7
        elif self.moisture_deviation < 0:
            # Soil is dry, so moisture uptake falls quickly, and less N is lost in the soil
            self.__wf5 = max(0.0, self.bias_moisture_h2o + (self.weight_moisture_h2o_3 * self.moisture_deviation))
            self.__wf6 = self.__wf4 * self.__wf5
            self.__wf8 = self.__wf6

        self.__nf3 = max(0.0, (self.bias_moisture_n2 + (self.weight_moisture_n2 * self.moisture_deviation)))

        self.__wf9 = 1
        ### Nitrogen ###
        if self.nitrogen_deviation > 0:
            # High nitrogen stresses the plant and makes water update slower
            self.__wf9 = max(0.0, self.bias_nitrogen_h2o + (self.weight_nitrogen_h2o * self.nitrogen_deviation))

        self.h2o_consumed_pred = self.__wf8 * self.__wf9
        self.n2_consumed_pred = self.__nf2 * self.__nf3

        environment.moisture = max(0.0, environment.moisture - self.h2o_consumed_pred)
        environment.nitrogen = max(0.0, environment.nitrogen - self.n2_consumed_pred)

        return environment

    def reset_gradients(self):
        self._g_base_moisture_loss = 0
        self._g_base_nitrogen_loss = 0

        self._g_weight_vapor = 0
        self._g_bias_vapor = 0

        self._g_weight_light_h2o = 0
        self._g_bias_light_h2o = 0

        self._g_weight_moisture_h2o_1 = 0
        self._g_weight_moisture_h2o_2 = 0
        self._g_weight_moisture_h2o_3 = 0
        self._g_bias_moisture_h2o = 0
        
        self._g_weight_nitrogen_h2o = 0
        self._g_bias_nitrogen_h2o = 0

        self._g_weight_moisture_n2 = 0
        self._g_bias_moisture_n2 = 0

        self._g_weight_light_n2 = 0
        self._g_bias_light_n2 = 0

    def shrink_gradients(self, factor: float = 0.1):
        self._g_base_moisture_loss*= factor
        self._g_base_nitrogen_loss*= factor

        self._g_weight_vapor*= factor
        self._g_bias_vapor*= factor

        self._g_weight_light_h2o*= factor
        self._g_bias_light_h2o*= factor

        self._g_weight_moisture_h2o_1*= factor
        self._g_weight_moisture_h2o_2*= factor
        self._g_weight_moisture_h2o_3*= factor
        self._g_bias_moisture_h2o*= factor
        
        self._g_weight_nitrogen_h2o*= factor
        self._g_bias_nitrogen_h2o*= factor

        self._g_weight_moisture_n2*= factor
        self._g_bias_moisture_n2*= factor

        self._g_weight_light_n2*= factor
        self._g_bias_light_n2*= factor


    def __backprop_moisture(self, moisture_error: float):
        """
        Backpropagates error through the moisture network and updates weights and biases (scaled by the learning rate)
        """
        e9 = moisture_error * self.__wf8
        self._g_bias_nitrogen_h2o += e9
        self._g_weight_nitrogen_h2o += e9 * self.nitrogen_deviation

        e8 = moisture_error * self.__wf9

        e5 = e8 * self.__wf4
        self._g_bias_moisture_h2o += e5

        if self.moisture_deviation > 0:
            self._g_weight_moisture_h2o_2 += e8 * self.moisture_deviation
            self._g_weight_moisture_h2o_1 += e5 * self.moisture_deviation
        elif self.moisture_deviation < 0:
            self._g_weight_moisture_h2o_3 += e5 * self.moisture_deviation

        e4 = e8 * self.__wf5

        e3 = e4 * self.__wf2
        self._g_bias_light_h2o += e3
        self._g_weight_light_h2o += e3 * self.light_deviation

        e2 = e4 * self.__wf3
        e1 = e2 * self.base_moisture_loss
        self._g_bias_vapor += e1
        self._g_weight_vapor += e1 * self.vpd_deviation

        self.base_moisture_loss -= e2 * self.__wf1

    def __backprop_nitrogen(self, nitrogen_error: float):
        e3 = nitrogen_error * self.__nf2
        self._g_bias_moisture_n2 += e3
        self._g_weight_moisture_n2 += e3 * self.moisture_deviation

        e2 = nitrogen_error * self.__nf3
        e1 = e2 * self.base_nitrogen_loss

        self._g_bias_light_n2 += e1
        self._g_weight_light_n2 += e1

        self._g_base_nitrogen_loss += e2 * self.__nf1

    def backprop(self, environment: PlantEnvironment):
        """
        Given a new set of environment stats, calculate the error in the last prediction, 
        propagating it back through the network and while updating weights and biases
        """
        moisture_actual = environment.moisture - self.moisture
        nitrogen_actual = environment.nitrogen - self.nitrogen

        moisture_error = self.h2o_consumed_pred - moisture_actual
        nitrogen_error = self.n2_consumed_pred - nitrogen_actual

        self.__backprop_moisture(moisture_error)
        self.__backprop_nitrogen(nitrogen_error)

    def update_weights(self, learn_rate: float = 0.01):
        
        self.base_moisture_loss -= self._g_base_moisture_loss * learn_rate
        self.base_nitrogen_loss -= self._g_base_nitrogen_loss * learn_rate

        self.weight_vapor -= self._g_weight_vapor * learn_rate
        self.bias_vapor -= self._g_bias_vapor * learn_rate

        self.weight_light_h2o -= self._g_weight_light_h2o * learn_rate
        self.bias_light_h2o -= self._g_bias_light_h2o * learn_rate

        self.weight_moisture_h2o_1 -= self._g_weight_moisture_h2o_1 * learn_rate
        self.weight_moisture_h2o_2 -= self._g_weight_moisture_h2o_2 * learn_rate
        self.weight_moisture_h2o_3 -= self._g_weight_moisture_h2o_3 * learn_rate
        self.bias_moisture_h2o -= self._g_bias_moisture_h2o * learn_rate
        
        self.weight_nitrogen_h2o -= self._g_weight_nitrogen_h2o * learn_rate
        self.bias_nitrogen_h2o -= self._g_bias_nitrogen_h2o * learn_rate

        self.weight_moisture_n2 -= self._g_weight_moisture_n2 * learn_rate
        self.bias_moisture_n2 -= self._g_bias_moisture_n2 * learn_rate

        self.weight_light_n2 -= self._g_weight_light_n2 * learn_rate
        self.bias_light_n2 -= self._g_bias_light_n2 * learn_rate
