from __future__ import annotations

import math
import time
from typing import Dict, List, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="SynOrgAI Digital Twin Heart API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PatientProfile(BaseModel):
    patient_id: str
    age: int = 45
    resting_hr: float = 72.0
    systolic_bp: float = 120.0
    diastolic_bp: float = 80.0
    ejection_fraction: float = 60.0
    notes: Optional[str] = None


class HeartMetrics(BaseModel):
    heart_rate: float
    cardiac_output_lpm: float
    stroke_volume_ml: float
    stress_index: float
    status: str


class SimulationRequest(BaseModel):
    patient_id: str
    heart_rate: float = Field(default=72.0, ge=30.0, le=220.0)
    stress_level: float = Field(default=0.2, ge=0.0, le=1.0)
    color_hex: str = "#e63946"


class Render3DFrame(BaseModel):
    timestamp: float
    phase: float
    scale: float
    heart_rate: float
    color_hex: str
    pulse_intensity: float


PROFILES: Dict[str, PatientProfile] = {}


def build_3d_frame(heart_rate: float, color_hex: str, timestamp: float) -&gt; dict:
    bpm = max(30.0, min(220.0, float(heart_rate)))
    freq_hz = bpm / 60.0
    phase = (timestamp * freq_hz) % 1.0
    # Dual-peak systolic/diastolic pulse wave approximation
    systole = math.exp(-((phase - 0.15) ** 2) / 0.008)
    diastole = 0.35 * math.exp(-((phase - 0.42) ** 2) / 0.015)
    pulse_intensity = min(1.0, systole + diastole)
    scale = 1.0 + 0.12 * pulse_intensity
    return Render3DFrame(
        timestamp=timestamp,
        phase=round(phase, 4),
        scale=round(scale, 4),
        heart_rate=bpm,
        color_hex=color_hex,
        pulse_intensity=round(pulse_intensity, 4),
    ).model_dump()


def compute_metrics(profile: PatientProfile, heart_rate: float, stress_level: float) -&gt; HeartMetrics:
    stroke_volume_ml = round(max(40.0, 75.0 * (profile.ejection_fraction / 60.0) - stress_level * 8.0), 2)
    cardiac_output_lpm = round((stroke_volume_ml * heart_rate) / 1000.0, 2)
    stress_index = round(min(1.0, max(0.0, stress_level + max(0.0, heart_rate - 100.0) / 120.0)), 2)

    if heart_rate &gt; 120 or stress_index &gt; 0.75:
        status = "elevated"
    elif heart_rate &lt; 50:
        status = "bradycardia"
    else:
        status = "normal"

    return HeartMetrics(
        heart_rate=heart_rate,
        cardiac_output_lpm=cardiac_output_lpm,
        stroke_volume_ml=stroke_volume_ml,
        stress_index=stress_index,
        status=status,
    )


def analyze_metrics(metrics: HeartMetrics) -&gt; dict:
    recommendations: List[str] = []
    if metrics.status == "elevated":
        recommendations.append("Reduce physical or emotional stress and monitor BPM.")
    elif metrics.status == "bradycardia":
        recommendations.append("Low resting heart rate detected; verify sensor reading.")
    else:
        recommendations.append("Cardiac parameters are within normal prototype bounds.")

    return {
        "risk_level": "high" if metrics.status == "elevated" else ("moderate" if metrics.status == "bradycardia" else "low"),
        "summary": f"Heart status is {metrics.status} at {metrics.heart_rate} BPM (CO: {metrics.cardiac_output_lpm} L/min).",
        "recommendations": recommendations,
    }


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "SynOrgAI Digital Twin Heart"}


@app.post("/simulate")
def simulate_step(req: SimulationRequest):
    if req.patient_id not in PROFILES:
        PROFILES[req.patient_id] = PatientProfile(patient_id=req.patient_id)

    profile = PROFILES[req.patient_id]
    metrics = compute_metrics(profile, req.heart_rate, req.stress_level)
    analysis = analyze_metrics(metrics)
    frame_3d = build_3d_frame(req.heart_rate, req.color_hex, time.time())

    return {
        "profile": profile.model_dump(),
        "metrics": metrics.model_dump(),
        "analysis": analysis,
        "render_3d": frame_3d,
    }


@app.get("/telemetry/{patient_id}")
def telemetry_frame(patient_id: str, heart_rate: float = 72.0, color_hex: str = "#e63946"):
    if patient_id not in PROFILES:
        PROFILES[patient_id] = PatientProfile(patient_id=patient_id)

    return {
        "patient_id": patient_id,
        "render_3d": build_3d_frame(heart_rate, color_hex, time.time()),
    }
    
