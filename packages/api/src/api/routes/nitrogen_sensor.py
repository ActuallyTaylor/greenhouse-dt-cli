from apiflask import APIBlueprint

from greenhouse_lib.models import NitrogenSensorAsset

nitrogen_sensor_bp = APIBlueprint('nitrogen_sensor_api', __name__)


@nitrogen_sensor_bp.post('/api/sensors/nitrogen')
@nitrogen_sensor_bp.input(NitrogenSensorAsset)
@nitrogen_sensor_bp.output({}, status_code=201)
def create_nitrogen_sensor(json_data: NitrogenSensorAsset):
    """Create a new nitrogen sensor"""
    pass


@nitrogen_sensor_bp.patch('/api/sensors/nitrogen')
@nitrogen_sensor_bp.input(NitrogenSensorAsset)
@nitrogen_sensor_bp.output({}, status_code=201)
def update_nitrogen_sensor(json_data: NitrogenSensorAsset):
    """Update an existing nitrogen sensor"""
    pass


@nitrogen_sensor_bp.get('/api/sensors/nitrogen/<sensorId>')
@nitrogen_sensor_bp.output(NitrogenSensorAsset, status_code=200)
def get_nitrogen_sensor_by_id(sensorId):
    """Retrieve a nitrogen sensor by ID"""
    pass


@nitrogen_sensor_bp.get('/api/sensors/nitrogen')
@nitrogen_sensor_bp.output(list[NitrogenSensorAsset], status_code=200)
def get_all_nitrogen_sensors():
    """Retrieve all nitrogen sensors"""
    pass


@nitrogen_sensor_bp.delete('/api/sensors/nitrogen/<sensorId>')
@nitrogen_sensor_bp.output({}, status_code=200)
def delete_nitrogen_sensor(sensorId):
    """Delete an existing nitrogen sensor"""
    pass
