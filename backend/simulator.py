import asyncio
import logging
import random
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import Bill, ChargingSession, Connector, Tariff, User, engine

TICK_SECONDS = 5  # real time between updates
SIM_MINUTES = 5   # charging time added per update, so changes are easy to see
BATTERY_KWH = 60
live_power = {}   # session id -> current power in kW


def finish(db, session, connector, now):
    session.status, session.end_time = "completed", now
    connector.status = "available"
    live_power.pop(session.id, None)
    tariff = db.scalar(select(Tariff).where(
        Tariff.station_id == connector.station_id,
        Tariff.start_hour <= session.start_time.hour,
        Tariff.end_hour > session.start_time.hour))
    db.add(Bill(session_id=session.id, created_at=now,
                amount_paise=round(session.energy_kwh * tariff.price_paise_per_kwh)))


def tick():
    now = datetime.now()
    with Session(engine) as db:
        users = db.scalars(select(User.id)).all()
        for connector in db.scalars(select(Connector)).all():
            session = db.scalar(select(ChargingSession).where(
                ChargingSession.connector_id == connector.id,
                ChargingSession.status == "active"))
            if session:
                if random.random() < 0.01:  # a fault stops the session, with no bill
                    session.status, session.end_time = "failed", now
                    connector.status = "faulted"
                    live_power.pop(session.id, None)
                    continue
                # charging slows down after 80% full
                taper = 1 if session.energy_kwh < 0.8 * BATTERY_KWH else 0.35
                power = connector.power_kw * 0.8 * taper
                session.energy_kwh = round(min(
                    BATTERY_KWH, session.energy_kwh + power * SIM_MINUTES / 60), 2)
                live_power[session.id] = round(power, 1)
                connector.status = "charging"
                if session.energy_kwh >= BATTERY_KWH or random.random() < 0.03:
                    finish(db, session, connector, now)
            elif connector.status == "available":
                chance = random.random()
                if chance < 0.02:  # a new car plugs in
                    db.add(ChargingSession(user_id=random.choice(users),
                                           connector_id=connector.id, start_time=now))
                    connector.status = "charging"
                elif chance < 0.022:
                    connector.status = "offline"
            elif connector.status == "charging" or random.random() < 0.05:
                connector.status = "available"  # repaired or back online
        db.commit()


async def run_forever():
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            logging.exception("Simulator update failed")
        await asyncio.sleep(TICK_SECONDS)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(run_forever())
    yield
    task.cancel()


router = APIRouter()


@router.get("/live")
def live():
    with Session(engine) as db:
        counts = db.execute(select(Connector.status, func.count())
                            .group_by(Connector.status)).all()
        active = db.scalars(select(ChargingSession)
                            .where(ChargingSession.status == "active")).all()
        return {
            "connectors": {status: count for status, count in counts},
            "sessions": [{"id": s.id, "connector_id": s.connector_id,
                          "energy_kwh": s.energy_kwh,
                          "power_kw": live_power.get(s.id, 0)} for s in active],
        }