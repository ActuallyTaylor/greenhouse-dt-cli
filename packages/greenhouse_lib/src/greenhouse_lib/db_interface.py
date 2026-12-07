import sys
from dataclasses import dataclass
from typing import NamedTuple

import dotenv
from influxdb_client.client.influxdb_client import InfluxDBClient
from influxdb_client.client.write.point import Point
from influxdb_client.client.write_api import SYNCHRONOUS

from urllib3.exceptions import NewConnectionError


class ActivePlant(NamedTuple):
    shelf: int
    pot: int


class DBConnectionError(Exception):
    pass


@dataclass
class PlantSnapshot:
    shelf: int
    pot: int
    stress: float | int | None
    nitrogen: float | int | None
    moisture: float | int | None
    light: float | int | None
    ph_level: float | int | None

    temperature: float | int | None
    humidity: float | int | None

class InfluxDBInterface:

    def __init__(self):

        env_vals = dotenv.dotenv_values()
        token = env_vals["INFLUXDB_TOKEN"]
        if token is None:
            print("Missing INFLUXDB_TOKEN in .env")
            sys.exit()
        self.org = env_vals["INFLUXDB_ORG"] or 'greenhouse'
        self.bucket = env_vals["INFLUXDB_ORG"] or 'greenhouse'
        url = "http://localhost:8086"

        self.client = InfluxDBClient(url, token=token)

    def write_snapshot(self, snapshot: PlantSnapshot):

        write_api = self.client.write_api(write_options=SYNCHRONOUS)

        points = []

        if snapshot.stress:
            points.append(
                Point("stress")
                .tag("shelf", snapshot.shelf)
                .tag("pot", snapshot.pot)
                .field("stress", float(snapshot.stress))
            )

        if snapshot.temperature:
            points.append(
                Point("temperature")
                .tag("shelf", snapshot.shelf)
                .tag("pot", snapshot.pot)
                .field("temperature", float(snapshot.temperature))
            )

        if snapshot.humidity:
            points.append(
                Point("humidity")
                .tag("shelf", snapshot.shelf)
                .tag("pot", snapshot.pot)
                .field("humidity", float(snapshot.humidity))
            )

        if snapshot.nitrogen:
            points.append(
                Point("nitrogen")
                .tag("shelf", snapshot.shelf)
                .tag("pot", snapshot.pot)
                .field("nitrogen", float(snapshot.nitrogen))
            )

        if snapshot.moisture:
            points.append(
                Point("moisture")
                .tag("shelf", snapshot.shelf)
                .tag("pot", snapshot.pot)
                .field("moisture", float(snapshot.moisture))
            )

        if snapshot.light:
            points.append(
                Point("light")
                .tag("shelf", snapshot.shelf)
                .tag("pot", snapshot.pot)
                .field("light", float(snapshot.light))
            )

        if snapshot.ph_level:
            points.append(
                Point("ph_level")
                .tag("shelf", snapshot.shelf)
                .tag("pot", snapshot.pot)
                .field("ph_level", float(snapshot.ph_level))
            )

        try:
            write_api.write(bucket=self.bucket, org=self.org, record=points)
        except NewConnectionError:
            raise DBConnectionError

    def read_snapshot(self, shelf: int, pot: int) -> PlantSnapshot:
        query_api = self.client.query_api()

        def get_value(measurement: str) -> float | None:
            query = f"""
            from(bucket: "greenhouse")
              |> range(start: -10m)
              |> filter(fn: (r) => r["shelf"] == "{shelf}")
              |> filter(fn: (r) => r["pot"] == "{pot}")
              |> filter(fn: (r) => r["_measurement"] == "{measurement}")
              |> last()
            """
            result = query_api.query(org=self.org, query=query)
            values = [record.get_value() for table in result for record in table.records]

            if len(values) == 0:
                return None

            return values[0]

        return PlantSnapshot(
            shelf=shelf,
            pot=pot,
            stress=get_value("stress"),
            temperature=get_value("temperature"),
            humidity=get_value("humidity"),
            nitrogen=get_value("nitrogen"),
            moisture=get_value("moisture"),
            light=get_value("light"),
            ph_level=get_value("ph_level")
        )

    def read_active_plants(self) -> list[ActivePlant]:
        """
        Retrieves a list of active plants and the shelves they are on.
        :return:
        """
        query_api = self.client.query_api()

        query = f"""
        from(bucket: "greenhouse")
          |> range(start: -24h)
          |> group(columns: ["shelf", "pot"])
          |> last()
          |> keep(columns: ["shelf", "pot", "_time"])
          |> group()
        """

        result = query_api.query(org=self.org, query=query)

        results: list[ActivePlant] = []
        for table in result:
            for record in table.records:
                # Get the shelf and pot from the query
                shelf: int = int(record["shelf"])
                pot: int = int(record["pot"])

                plant = ActivePlant(shelf, pot)

                if plant not in results:
                    results.append(plant)

        return results