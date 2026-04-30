from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Challan(Base):
    __tablename__ = "challans"

    id = Column(Integer, primary_key=True, index=True)
    challan_id = Column(String, unique=True, index=True)
    track_id = Column(Integer, index=True)
    vehicle_type = Column(String, default="Unknown")
    license_plate = Column(String, default="UNKNOWN")
    detected_speed = Column(Float)
    speed_limit = Column(Float)
    fine_amount = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)
    snapshot_path = Column(String, nullable=True)
    video_source = Column(String, nullable=True)
    status = Column(String, default="issued")   # issued | paid | pending
    location = Column(String, default="Main Road, Speed Camera 1")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String, unique=True, index=True)
    filename = Column(String)
    status = Column(String, default="queued")   # queued | processing | completed | failed
    progress = Column(Float, default=0.0)
    total_frames = Column(Integer, default=0)
    processed_frames = Column(Integer, default=0)
    vehicles_detected = Column(Integer, default=0)
    challans_issued = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


def create_tables():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
