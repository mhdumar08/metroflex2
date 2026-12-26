"""Read-only network and journey planning endpoints; no ticket state changes."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from database import get_db
from models import Station
from fares_api import serialize_station, require_station, standard_fare
from fare_rules import FareType, fare_for
from route_rules import CORRIDORS, GRAPH
from route_service import route_stations
from network_rules import route_legs

router = APIRouter(prefix="/network", tags=["Network and journey planner"])

LINE_NAMES = {"Blue": "Blue line", "Green": "Green line", "Yellow": "Phase II branch (modeled)"}

def no_cache(response: Response):
    response.headers["Cache-Control"] = "no-store"

@router.get("", dependencies=[Depends(no_cache)])
def network(db: Session = Depends(get_db)):
    rows = db.scalars(select(Station).order_by(Station.code)).all()
    return {
        "demo_only": True,
        "topology": "metroflex_prototype_v1",
        "corridors": [{"id": name, "label": LINE_NAMES.get(name, name),
                       "station_codes": list(codes)} for name, codes in CORRIDORS.items()],
        "stations": [serialize_station(row) for row in rows if row.code in GRAPH],
        "missing_codes": sorted(set(GRAPH) - {row.code for row in rows}),
        "unmapped_active_stations": [serialize_station(row) for row in rows
                                     if row.code not in GRAPH and row.is_active],
        "note": "Schematic prototype topology, not an official or live CMRL network. The Phase II branch connection follows existing MetroFlex routing rules.",
    }

@router.get("/plan", dependencies=[Depends(no_cache)])
def plan(source_id: int = Query(gt=0), destination_id: int = Query(gt=0),
         fare_type: FareType = "discounted", db: Session = Depends(get_db)):
    if source_id == destination_id:
        raise HTTPException(400, "Choose different boarding and destination stations")
    require_station(db, source_id)
    require_station(db, destination_id)
    path = route_stations(db, source_id, destination_id)
    if len(path) < 2:
        raise HTTPException(404, "No available route in the configured MetroFlex network")
    codes = [station.code for station in path]
    by_code = {station.code: station for station in path}
    legs = route_legs(codes)
    standard = standard_fare(db, source_id, destination_id)
    return {
        "demo_only": True,
        "source_id": source_id, "destination_id": destination_id,
        "fare_type": fare_type, "currency": "INR",
        "standard_fare_paise": standard, "amount_paise": fare_for(standard, fare_type),
        "stop_count": len(path) - 1, "interchange_count": len(legs) - 1,
        "route": [serialize_station(station) for station in path],
        "legs": [{"line": leg["line"], "label": LINE_NAMES.get(leg["line"], leg["line"]),
                  "stops": len(leg["station_codes"]) - 1,
                  "station_codes": leg["station_codes"],
                  "from_station": serialize_station(by_code[leg["station_codes"][0]]),
                  "to_station": serialize_station(by_code[leg["station_codes"][-1]])} for leg in legs],
        "interchanges": [{"station": serialize_station(by_code[previous["station_codes"][-1]]),
                          "from_line": previous["line"], "to_line": following["line"]}
                         for previous, following in zip(legs, legs[1:])],
        "route_basis": "deterministic_minimum_stop_path_used_by_virtual_gates",
        "quote_only": True,
    }
