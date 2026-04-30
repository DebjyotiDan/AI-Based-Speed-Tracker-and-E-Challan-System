import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# On Render, persistent disk is mounted at /app/data
# Locally, falls back to backend/ folder
DATA_DIR = "/app/data" if os.path.exists("/app/data") else BASE_DIR

UPLOAD_DIR    = os.path.join(DATA_DIR, "uploads")
SNAPSHOTS_DIR = os.path.join(DATA_DIR, "snapshots")

# YOLO model (auto-downloaded on first run)
MODEL_PATH = "yolov8n.pt"

# COCO class IDs for vehicles: car=2, motorcycle=3, bus=5, truck=7
VEHICLE_CLASS_IDS = [2, 3, 5, 7]

# Maps COCO class names → display label
COCO_TO_LABEL = {
    "car":        "Car",
    "truck":      "Truck",
    "bus":        "Bus",
    "motorbike":  "Motorcycle",
    "motorcycle": "Motorcycle",
    "bicycle":    "Bicycle",
}

CONFIDENCE_THRESHOLD = 0.40

# Virtual lines as fraction of frame height
LINE_A_RATIO = 0.35
LINE_B_RATIO = 0.65

# Real-world distance between the two virtual lines (meters)
REAL_DISTANCE_METERS = 10.0

# Speed limit (km/h)
SPEED_LIMIT_KMH = 60.0

# Fine tiers: (min_speed_inclusive, max_speed_exclusive, fine_INR)
FINE_TIERS = [
    (60,  80,   500),
    (80,  100, 1000),
    (100, 999, 2000),
]

# Process every Nth frame
FRAME_SKIP = 2

# Database — stored on persistent disk on Render, locally in backend/
DATABASE_URL = f"sqlite:///{os.path.join(DATA_DIR, 'echallan.db')}"

# CORS — allow all origins (restrict in production if needed)
ALLOWED_ORIGINS = ["*"]
