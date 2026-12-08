from pydantic import BaseModel


class PlantAsset(BaseModel):
    id: int
    family: str


class PotAsset(BaseModel):
    id: int
    plant: PlantAsset
    pump: PumpAsset
    moisture_sensor: MoistureSensorAsset
    nitrogen_sensor: NitrogenSensorAsset
    ph_sensor: PHSensorAsset


class SensorAsset(BaseModel): 
    id: int
    sensor_value: float


class MoistureSensorAsset(SensorAsset):
    pass


class LightSensorAsset(SensorAsset):
    pass

class TempHumiditySensorAsset(SensorAsset):
    temperature_value: float
    humidity_value: float

class PHSensorAsset(SensorAsset):
    pass

class NitrogenSensorAsset(SensorAsset):
    pass

class ActuatorAsset(BaseModel):
    id: int
    power_state: bool

class LightSwitchAsset (ActuatorAsset):
    pass

class PumpAsset (ActuatorAsset):
    pass

class ShelfAsset(BaseModel):
    id: int
    temp_humid_sensor: TempHumiditySensorAsset | None
    pots: list[PotAsset]

    def pot(self, id: int) -> PotAsset | None:
        return next((pot for pot in self.pots if pot.id == id), None)


class GreenhouseAsset(BaseModel):
    light_sensor: LightSensorAsset
    light_switch: LightSwitchAsset
    shelves: list[ShelfAsset]

    def shelf(self, id: int) -> ShelfAsset | None:
        return next((shelf for shelf in self.shelves if shelf.id == id), None)

    