def reward(old_stress: float, new_stress: float) -> float:
    """
    Calculates a reward based both on the current stress and 
    the amount the stress has improved.
    Stress is a positive value, but high stress is bad
    """
    return 5 + (25 * (old_stress - new_stress)) - (new_stress / 2)

def consumption_reward(old_stress: float, new_stress: float, water_used: int, nutrient_used: int):
    stress_reward = reward(old_stress, new_stress)

    return stress_reward - (0.5 * ((2 ** water_used) + (2 ** nutrient_used) - 2))

def age_reward(step_number: int, old_stress: float, new_stress: float, water_used: int, nutrient_used: int):
    reward = consumption_reward(old_stress, new_stress, water_used, nutrient_used)
    return reward + step_number / 100
