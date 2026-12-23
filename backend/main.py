from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import Bill, ChargingSession, Connector, Station, Tariff, engine
from simulator import lifespan, router

app = FastAPI(title="EV Charging API", lifespan=lifespan)
app.include_router(router)
# Lets the React website (port 5173) call this API
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])


def as_dict(row):
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


@app.get("/stations")
def list_stations(city: str | None = None):
    with Session(engine) as db:
        query = select(Station)
        if city:
            query = query.where(func.lower(Station.city) == city.lower())
        return [as_dict(s) for s in db.scalars(query)]


@app.get("/stations/{station_id}")
def get_station(station_id: int):
    with Session(engine) as db:
        station = db.get(Station, station_id)
        if not station:
            raise HTTPException(404, "Station not found")
        connectors = db.scalars(select(Connector).where(Connector.station_id == station_id))
        return {**as_dict(station), "connectors": [as_dict(c) for c in connectors]}


@app.get("/sessions")
def list_sessions(status: str | None = None, limit: int = Query(20, ge=1, le=200)):
    with Session(engine) as db:
        query = select(ChargingSession).order_by(ChargingSession.start_time.desc())
        if status:
            query = query.where(ChargingSession.status == status)
        return [as_dict(s) for s in db.scalars(query.limit(limit))]


@app.get("/cost")
def estimate_cost(station_id: int, energy_kwh: float = Query(gt=0, le=200),
                  hour: int = Query(ge=0, le=23)):
    with Session(engine) as db:
        tariff = db.scalar(select(Tariff).where(
            Tariff.station_id == station_id,
            Tariff.start_hour <= hour, Tariff.end_hour > hour))
        if not tariff:
            raise HTTPException(404, "No tariff for this station")
        return {"cost_rupees": round(energy_kwh * tariff.price_paise_per_kwh / 100, 2)}


@app.get("/analytics")
def analytics():
    with Session(engine) as db:
        energy = db.scalar(select(func.sum(ChargingSession.energy_kwh))) or 0
        revenue = db.scalar(select(func.sum(Bill.amount_paise))) or 0
        active = db.scalar(select(func.count()).where(ChargingSession.status == "active"))
        return {"total_energy_kwh": round(energy, 2),
                "revenue_rupees": revenue / 100,
                "active_sessions": active}