from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class ChallanOut(BaseModel):
    id: int
    challan_id: str
    track_id: int
    vehicle_type: str
    license_plate: str
    detected_speed: float
    speed_limit: float
    fine_amount: float
    timestamp: datetime
    snapshot_path: Optional[str] = None
    video_source: Optional[str] = None
    status: str
    location: str

    model_config = {"from_attributes": True}


class ChallanListOut(BaseModel):
    total: int
    page: int
    per_page: int
    challans: List[ChallanOut]


class JobOut(BaseModel):
    job_id: str
    filename: str
    status: str
    progress: float
    total_frames: int
    processed_frames: int
    vehicles_detected: int
    challans_issued: int
    error_message: Optional[str] = None

    model_config = {"from_attributes": True}


class AnalyticsOut(BaseModel):
    total_challans: int
    total_fine_collected: float
    avg_speed: float
    max_speed: float
    speed_distribution: dict
    vehicle_type_breakdown: dict
    hourly_violations: dict
    recent_challans: List[ChallanOut]
