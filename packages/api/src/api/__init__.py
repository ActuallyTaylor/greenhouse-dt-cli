
from apiflask import APIFlask
from api.api import API

app = APIFlask("greenhouse_dt_api")

# Import and register all blueprints
from api.routes import (
    light_switch_bp,
    decision_bp
)

app.register_blueprint(light_switch_bp)
app.register_blueprint(decision_bp)

def main() -> None:
    api = API()
    app.run()
