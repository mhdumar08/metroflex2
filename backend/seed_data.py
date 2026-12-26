"""Import supplied CMRL chart into existing Station and Fare models.

Safe to repeat; conflicting records cause rollback rather than replacement.
Run: python seed_data.py
"""
import csv
from pathlib import Path
from fare_rules import fare_for

DATA = Path(__file__).resolve().parent.parent / "data"

def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def read_dataset():
    stations = rows("stations.csv")
    codes = {r["code"] for r in stations}
    if len(stations) != 51 or len(codes) != 51:
        raise ValueError("Expected 51 unique station codes")
    expected = {(s, d) for s in codes for d in codes if s != d}

    def fare_matrix(filename, valid_amounts):
        result = {}
        for r in rows(filename):
            pair = (r["source_code"], r["destination_code"])
            amount = int(r["amount_paise"])
            if pair in result or pair not in expected or amount not in valid_amounts:
                raise ValueError(f"Invalid or duplicate fare: {pair}")
            result[pair] = amount
        if set(result) != expected:
            raise ValueError(f"Incomplete matrix: {filename}")
        if any(amount != result[d, s] for (s, d), amount in result.items()):
            raise ValueError(f"Asymmetric matrix: {filename}")
        return result

    standard = fare_matrix("fares.csv", {1000, 2000, 3000, 4000, 5000})
    discounted = fare_matrix("discounted_fares.csv", {800, 1600, 2400, 3200, 4000})
    if any(fare_for(amount) != discounted[pair] for pair, amount in standard.items()):
        raise ValueError("Discounted matrix does not match standard fares")
    return stations, standard

def boolean(value):
    if value not in {"true", "false"}:
        raise ValueError(f"Invalid boolean: {value}")
    return value == "true"

def seed():
    from sqlalchemy import select
    from database import SessionLocal
    from models import Station, Fare

    stations, fares = read_dataset()
    with SessionLocal() as db:
        try:
            by_code = {s.code: s for s in db.scalars(select(Station)).all()}
            added_stations = 0
            for row in stations:
                fields = {
                    "code": row["code"], "name": row["name"], "line": row["line"],
                    "is_interchange": boolean(row["is_interchange"]),
                    "is_active": boolean(row["is_active"]),
                }
                station = by_code.get(fields["code"])
                if station is None:
                    station = Station(**fields)
                    db.add(station)
                    by_code[station.code] = station
                    added_stations += 1
                elif any(getattr(station, k) != v for k, v in fields.items()):
                    raise ValueError(f"Existing station differs: {station.code}")
            db.flush()
            existing = {
                (f.source_id, f.destination_id): f.amount_paise
                for f in db.scalars(select(Fare)).all()
            }
            added_fares = 0
            for (s, d), amount in fares.items():
                key = (by_code[s].id, by_code[d].id)
                if key in existing:
                    if existing[key] != amount:
                        raise ValueError(f"Existing fare differs: {s} -> {d}")
                else:
                    db.add(Fare(source_id=key[0], destination_id=key[1], amount_paise=amount))
                    added_fares += 1
            db.commit()
        except Exception:
            db.rollback()
            raise
    print("MetroFlex fare dataset imported successfully.")
    print(f"Validated: {len(stations)} stations, {len(fares)} directed standard fares.")
    print(f"Inserted: {added_stations} stations, {added_fares} fares.")
    print("Discounted fares: verified against the second PDF (derived at quote time).")

if __name__ == "__main__":
    seed()
