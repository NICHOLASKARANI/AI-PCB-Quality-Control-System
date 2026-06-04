# backend/main.py - Working version for Windows
"""
VisionGuard AI - PCB Quality Control Platform
Simplified working version for Windows development
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field

# Try importing redis, provide fallback
try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    print("Redis not available - using in-memory storage")

# Try importing asyncpg, provide fallback
try:
    import asyncpg
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    print("asyncpg not available - using in-memory storage")

# ==================== Configuration ====================

class Settings:
    APP_NAME: str = "VisionGuard AI"
    VERSION: str = "2.0.0"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://visionguard:visionguard_secret@localhost:5432/visionguard_db")
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

settings = Settings()

# ==================== In-Memory Storage ====================

class InMemoryDB:
    """Simple in-memory database for development"""
    def __init__(self):
        self.users = {}
        self.inspections = []
        self.defects = []
        self.batches = {}
        self.cameras = {}
        self._init_sample_data()
    
    def _init_sample_data(self):
        """Initialize with sample data"""
        from passlib.context import CryptContext
        pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        
        # Sample users
        self.users = {
            "admin": {
                "id": str(uuid4()),
                "username": "admin",
                "full_name": "System Admin",
                "email": "admin@minewing.com",
                "hashed_password": pwd_context.hash("admin123"),
                "role": "admin",
                "is_active": True
            },
            "operator1": {
                "id": str(uuid4()),
                "username": "operator1",
                "full_name": "John Operator",
                "email": "operator1@minewing.com",
                "hashed_password": pwd_context.hash("operator123"),
                "role": "operator",
                "is_active": True
            }
        }
        
        # Sample cameras
        self.cameras = {
            "cam-1": {
                "id": "cam-1",
                "name": "SMT Line Camera 1",
                "stream_url": "rtsp://192.168.1.101/stream1",
                "location": "SMT Line - Station 1",
                "line_number": 1,
                "status": "active"
            },
            "cam-2": {
                "id": "cam-2",
                "name": "Assembly Camera 1",
                "stream_url": "rtsp://192.168.2.101/stream1",
                "location": "Assembly Line - Station 1",
                "line_number": 2,
                "status": "active"
            }
        }
        
        # Sample batch
        batch_id = str(uuid4())
        self.batches[batch_id] = {
            "id": batch_id,
            "batch_number": "BATCH-2024-001",
            "product_name": "IoT Controller v2",
            "product_sku": "IOT-CTRL-V2",
            "quantity_planned": 1000,
            "quantity_produced": 0,
            "quantity_defective": 0,
            "status": "in_progress",
            "started_at": datetime.now().isoformat()
        }
        
        # Sample inspections
        for i in range(50):
            inspection_id = str(uuid4())
            inspection = {
                "id": inspection_id,
                "batch_id": batch_id,
                "camera_id": "cam-1",
                "operator_id": self.users["operator1"]["id"],
                "overall_result": "pass" if i % 4 != 0 else "fail",
                "ai_confidence": 0.95 if i % 4 != 0 else 0.72,
                "processing_time_ms": 85.5 + (i * 2),
                "inspection_timestamp": (datetime.now() - timedelta(minutes=i*30)).isoformat(),
                "created_at": datetime.now().isoformat()
            }
            self.inspections.append(inspection)
            
            if i % 4 == 0:
                defect = {
                    "id": str(uuid4()),
                    "inspection_id": inspection_id,
                    "batch_id": batch_id,
                    "defect_type": "solder_bridge" if i % 8 == 0 else "missing_component",
                    "severity": "critical" if i % 8 == 0 else "major",
                    "confidence": 0.89,
                    "bbox_x": 150.0 + i,
                    "bbox_y": 200.0 + i,
                    "bbox_width": 45.0,
                    "bbox_height": 35.0,
                    "component_reference": f"R{i+1}",
                    "created_at": datetime.now().isoformat()
                }
                self.defects.append(defect)

db = InMemoryDB()

# ==================== Auth ====================

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

async def get_current_user(token: str = Depends(oauth2_scheme)):
    """Simple auth for development"""
    if not token:
        return db.users.get("operator1")  # Default user
    # In production, validate JWT token
    return db.users.get("operator1")

# ==================== FastAPI App ====================

app = FastAPI(
    title="VisionGuard AI - PCB Quality Control",
    description="Enterprise AI-powered PCB inspection platform",
    version="2.0.0",
    docs_url="/api/docs"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== Routes ====================

@app.get("/")
async def root():
    return {
        "name": "VisionGuard AI",
        "version": settings.VERSION,
        "status": "operational",
        "timestamp": datetime.now().isoformat(),
        "database": "in-memory (dev mode)",
        "redis": "unavailable (dev mode)"
    }

@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "healthy",
        "uptime": "2h 34m",
        "active_cameras": 2,
        "inspections_today": len([i for i in db.inspections if i["overall_result"] == "pass"]),
        "model_version": "yolov12-pcb-v3.2",
        "timestamp": datetime.now().isoformat()
    }

@app.post("/api/v1/auth/login")
async def login(username: str, password: str):
    """Simple login for development"""
    user = db.users.get(username)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    if not pwd_context.verify(password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    return {
        "access_token": "dev-token-" + user["id"],
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"]
        }
    }

@app.get("/api/v1/analytics/dashboard")
async def get_dashboard():
    """Get dashboard metrics"""
    total = len(db.inspections)
    failed = len([i for i in db.inspections if i["overall_result"] == "fail"])
    passed = total - failed
    
    # Count defects by type
    defect_counts = {}
    for d in db.defects:
        dtype = d["defect_type"]
        defect_counts[dtype] = defect_counts.get(dtype, 0) + 1
    
    top_defects = sorted(defect_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    
    return {
        "total_inspections": total,
        "defect_rate": round((failed / total * 100), 2) if total > 0 else 0,
        "first_pass_yield": round((passed / total * 100), 2) if total > 0 else 100,
        "top_defects": [{"type": t, "count": c} for t, c in top_defects],
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/v1/analytics/production-stats")
async def get_production_stats():
    """Get production statistics"""
    return {
        "active_lines": 2,
        "total_batches": len(db.batches),
        "average_cycle_time": 85.5,
        "oee": 87.3
    }

@app.get("/api/v1/inspections")
async def get_inspections(limit: int = 20):
    """Get recent inspections"""
    return {
        "inspections": db.inspections[-limit:],
        "total": len(db.inspections)
    }

@app.get("/api/v1/inspections/{inspection_id}")
async def get_inspection(inspection_id: str):
    """Get inspection details"""
    inspection = next((i for i in db.inspections if i["id"] == inspection_id), None)
    if not inspection:
        raise HTTPException(status_code=404, detail="Inspection not found")
    
    # Get related defects
    defects = [d for d in db.defects if d["inspection_id"] == inspection_id]
    
    return {**inspection, "defects": defects}

@app.post("/api/v1/inspections/analyze")
async def analyze_pcb():
    """Mock PCB analysis"""
    import random
    
    inspection_id = str(uuid4())
    has_defect = random.random() > 0.7
    
    inspection = {
        "id": inspection_id,
        "batch_id": list(db.batches.keys())[0],
        "camera_id": "cam-1",
        "operator_id": db.users["operator1"]["id"],
        "overall_result": "fail" if has_defect else "pass",
        "ai_confidence": random.uniform(0.75, 0.99),
        "processing_time_ms": random.uniform(50, 200),
        "inspection_timestamp": datetime.now().isoformat(),
        "created_at": datetime.now().isoformat()
    }
    
    db.inspections.append(inspection)
    
    defects = []
    if has_defect:
        defect_types = ["solder_bridge", "missing_component", "wrong_orientation", "insufficient_solder"]
        for _ in range(random.randint(1, 3)):
            defect = {
                "id": str(uuid4()),
                "inspection_id": inspection_id,
                "batch_id": inspection["batch_id"],
                "defect_type": random.choice(defect_types),
                "severity": random.choice(["critical", "major", "minor"]),
                "confidence": random.uniform(0.85, 0.99),
                "bbox_x": random.uniform(0, 500),
                "bbox_y": random.uniform(0, 500),
                "bbox_width": random.uniform(20, 100),
                "bbox_height": random.uniform(20, 100),
                "component_reference": f"R{random.randint(1, 50)}",
                "created_at": datetime.now().isoformat()
            }
            db.defects.append(defect)
            defects.append(defect)
    
    return {**inspection, "defects": defects}

@app.get("/api/v1/cameras")
async def get_cameras():
    """Get all cameras"""
    return {"cameras": list(db.cameras.values())}

@app.get("/api/v1/batches")
async def get_batches():
    """Get all batches"""
    batches = []
    for batch_id, batch in db.batches.items():
        batch_inspections = [i for i in db.inspections if i["batch_id"] == batch_id]
        batch["total_inspected"] = len(batch_inspections)
        batch["total_passed"] = len([i for i in batch_inspections if i["overall_result"] == "pass"])
        batches.append(batch)
    return {"batches": batches}

# ==================== WebSocket ====================

@app.websocket("/ws/inspection-feed")
async def inspection_feed(websocket: WebSocket):
    """Real-time inspection feed"""
    await websocket.accept()
    try:
        while True:
            # Send latest inspection data
            if db.inspections:
                latest = db.inspections[-1]
                await websocket.send_json(latest)
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket error: {e}")

# ==================== Main ====================

if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("🚀 VisionGuard AI - Starting Development Server")
    print("=" * 60)
    print(f"📊 API Documentation: http://localhost:8000/api/docs")
    print(f"🔌 WebSocket: ws://localhost:8000/ws/inspection-feed")
    print(f"👤 Default Users:")
    print(f"   - admin / admin123 (admin role)")
    print(f"   - operator1 / operator123 (operator role)")
    print("=" * 60)
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )