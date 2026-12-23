import random
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from models import Base, Bill, ChargingSession, Connector, Station, Tariff, User, engine

random.seed(42)  # same sample data on every run
now = datetime.now()

STATIONS = [
    ("Indiranagar Hub", "Bengaluru", 12.9784, 77.6408),
    ("Whitefield Point", "Bengaluru", 12.9698, 77.7500),
    ("Electronic City Plaza", "Bengaluru", 12.8452, 77.6602),
    ("Koramangala Stop", "Bengaluru", 12.9352, 77.6245),
    ("Hebbal Junction", "Bengaluru", 13.0358, 77.5970),
    ("Mysuru Highway", "Mysuru", 12.2958, 76.6394),
    ("Anna Nagar Hub", "Chennai", 13.0850, 80.2101),
    ("Gachibowli Point", "Hyderabad", 17.4401, 78.3489),
    ("Hinjewadi Plaza", "Pune", 18.5913, 73.7389),
    ("Andheri Stop", "Mumbai", 19.1136, 72.8697),
]
PLUGS = [("CCS2", 60), ("CCS2", 150), ("CHAdeMO", 50), ("Type 2", 22)]
PRICES = [(0, 6, 1400), (6, 18, 1800), (18, 24, 2200)]  # start, end, paise per kWh


def price_at(hour):
    return next(price for start, end, price in PRICES if start <= hour < end)


# Deletes old data first, so running this twice does not create duplicates
Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)

with Session(engine) as db:
    users = [User(name=f"User {i}", email=f"user{i}@example.com") for i in range(1, 21)]
    stations = [Station(name=n, city=c, latitude=lat, longitude=lon) for n, c, lat, lon in STATIONS]
    db.add_all(users + stations)
    db.flush()  # gives every user and station an id

    connectors = []
    for station in stations:
        for plug, power in random.sample(PLUGS, 3):
            connectors.append(Connector(station_id=station.id, type=plug, power_kw=power))
        for start, end, price in PRICES:
            db.add(Tariff(station_id=station.id, start_hour=start, end_hour=end,
                          price_paise_per_kwh=price))
    db.add_all(connectors)
    db.flush()

    # 150 past sessions: 5 per connector, each on a different day
    for connector in connectors:
        for days_ago in random.sample(range(1, 31), 5):
            start = (now - timedelta(days=days_ago)).replace(
                hour=random.randint(6, 21), minute=random.randint(0, 59))
            minutes = random.randint(20, 90)
            energy = round(min(connector.power_kw * minutes / 60 * random.uniform(0.6, 0.9), 60), 2)
            session = ChargingSession(
                user_id=random.choice(users).id, connector_id=connector.id,
                start_time=start, end_time=start + timedelta(minutes=minutes),
                energy_kwh=energy, status="completed")
            db.add(session)
            db.flush()
            db.add(Bill(session_id=session.id, created_at=session.end_time,
                        amount_paise=round(energy * price_at(start.hour))))

    # A few live sessions, plus one faulted and one offline connector
    picked = random.sample(connectors, 7)
    for connector in picked[:5]:
        minutes = random.randint(5, 30)
        connector.status = "charging"
        db.add(ChargingSession(
            user_id=random.choice(users).id, connector_id=connector.id,
            start_time=now - timedelta(minutes=minutes),
            energy_kwh=round(min(connector.power_kw * minutes / 60 * 0.7, 60), 2)))
    picked[5].status = "faulted"
    picked[6].status = "offline"
    db.commit()

    for model in (User, Station, Connector, Tariff, ChargingSession, Bill):
        print(f"{model.__tablename__}: {db.query(model).count()}")