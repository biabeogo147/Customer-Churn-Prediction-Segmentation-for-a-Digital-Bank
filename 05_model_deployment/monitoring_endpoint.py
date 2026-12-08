"""Read the latest completed synthetic monitoring run."""

import json
import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException


router = APIRouter()
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "06_model_monitoring" / "output"
Scenario = Literal["normal", "telemetry", "financial"]


@router.get("/monitoring")
def monitoring(scenario: Scenario = "normal"):
    output = Path(os.environ.get("CAPSTONE_MONITORING_DIR", DEFAULT_OUTPUT))
    try:
        if (output / "run_failure.json").exists():
            raise HTTPException(503, "Kiểm tra dữ liệu hoặc pipeline. Lần giám sát gần nhất không đạt đối soát.")
        payload = json.loads((output / "monitoring.json").read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise HTTPException(503, "Generate the Module 7 monitoring evidence before viewing this page.") from error
    except (OSError, json.JSONDecodeError) as error:
        raise HTTPException(503, "The latest monitoring evidence could not be read.") from error
    entry = payload.get(scenario) if isinstance(payload, dict) else None
    if not isinstance(entry, dict) or entry.get("scenario") != scenario:
        raise HTTPException(503, "The monitoring file does not contain a complete result for this scenario.")
    return entry
