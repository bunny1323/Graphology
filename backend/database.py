import os
import logging
from datetime import datetime
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import (
    create_engine, text, Column, Integer, String,
    Text, DateTime, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

load_dotenv()
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL:
    if DATABASE_URL.startswith("mysql://"):
        DATABASE_URL = DATABASE_URL.replace("mysql://", "mysql+pymysql://", 1)
elif all(os.getenv(name) for name in ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE")):
    mysql_host = os.getenv("MYSQL_HOST")
    mysql_port = os.getenv("MYSQL_PORT", "3306")
    mysql_user = quote_plus(os.getenv("MYSQL_USER"))
    mysql_password = quote_plus(os.getenv("MYSQL_PASSWORD"))
    mysql_database = quote_plus(os.getenv("MYSQL_DATABASE"))
    DATABASE_URL = (
        f"mysql+pymysql://{mysql_user}:{mysql_password}"
        f"@{mysql_host}:{mysql_port}/{mysql_database}"
    )
else:
    raise RuntimeError(
        "Database is not configured. Set DATABASE_URL or "
        "MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, and MYSQL_DATABASE."
    )

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=280,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id          = Column(Integer, primary_key=True, index=True)
    email       = Column(String(150), unique=True, index=True, nullable=False)
    name        = Column(String(100))
    avatar_url  = Column(String(300))
    provider    = Column(String(30))
    provider_id = Column(String(100))
    created_at  = Column(DateTime, default=datetime.utcnow)

    analyses = relationship("Analysis", back_populates="user")


class Analysis(Base):
    __tablename__ = "analyses"

    id                = Column(Integer, primary_key=True, index=True)
    user_id           = Column(Integer, ForeignKey("users.id"), nullable=False)
    personality_traits = Column(Text)
    disclaimer        = Column(Text)
    report_json       = Column(Text, nullable=True)
    created_at        = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="analyses")


# ---------------------------------------------------------------------------
# MySQL model — Appointment
# ---------------------------------------------------------------------------

class Appointment(Base):
    __tablename__ = "appointments"

    id                 = Column(Integer, primary_key=True, index=True)
    name               = Column(String(100), nullable=False)
    email              = Column(String(150), nullable=False)
    phone              = Column(String(20), nullable=False)
    preferred_datetime = Column(DateTime, nullable=False)
    message            = Column(Text)
    status             = Column(String(20), default="pending")
    created_at         = Column(DateTime, default=datetime.utcnow)


# ---------------------------------------------------------------------------
# Create tables
# ---------------------------------------------------------------------------

def get_db():
    """Shared database session for users, analyses, and appointments."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()