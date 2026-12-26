"""Resolve route codes to dynamic PostgreSQL station IDs."""
from sqlalchemy import select
from models import Station
from route_rules import planned_route

def route_stations(db, source_id, destination_id):
    stations = db.scalars(select(Station).where(Station.is_active.is_(True))).all()
    by_id = {station.id: station for station in stations}
    by_code = {station.code: station for station in stations}
    if source_id not in by_id or destination_id not in by_id:
        return []
    path = planned_route(by_id[source_id].code, by_id[destination_id].code, by_code)
    return [by_code[code] for code in path]
