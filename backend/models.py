from datetime import datetime
from pathlib import Path

from sqlalchemy import ForeignKey, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# The database file is created next to this file, inside backend/
DB_PATH = Path(__file__).parent / "ev_charging.db"
engine = create_engine(f"sqlite:///{DB_PATH}")


# SQLite ignores links between tables unless this is switched on
@event.listens_for(engine, "connect")
def enable_foreign_keys(connection, record):
    connection.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)


class Station(Base):
    __tablename__ = "stations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    city: Mapped[str]
    latitude: Mapped[float]
    longitude: Mapped[float]


class Connector(Base):
    __tablename__ = "connectors"
    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"))
    type: Mapped[str]  # CCS2, CHAdeMO or Type 2
    power_kw: Mapped[float]
    status: Mapped[str] = mapped_column(default="available")  # available, charging, faulted, offline


class Tariff(Base):
    __tablename__ = "tariffs"
    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"))
    start_hour: Mapped[int]  # 0 to 23
    end_hour: Mapped[int]  # 1 to 24
    price_paise_per_kwh: Mapped[int]  # money is stored in paise to avoid rounding errors


class ChargingSession(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    connector_id: Mapped[int] = mapped_column(ForeignKey("connectors.id"))
    start_time: Mapped[datetime]
    end_time: Mapped[datetime | None]  # empty while still charging
    energy_kwh: Mapped[float] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(default="active")  # active, completed, failed


class Bill(Base):
    __tablename__ = "bills"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), unique=True)
    amount_paise: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("Tables created:", ", ".join(Base.metadata.tables))