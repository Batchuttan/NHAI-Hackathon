"""Standalone generator script to export clearly labeled synthetic demo DPR files locally."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"

# If launched with global Python instead of backend/.venv, delegate cleanly to backend/.venv
if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
    raise SystemExit(subprocess.call([str(VENV_PYTHON), __file__, *sys.argv[1:]]))

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.demo_service import (  # noqa: E402
    build_boq_xlsx,
    build_cost_estimate_xlsx,
    build_dpr_report_pdf,
    build_gad_drawing_pdf,
    build_technical_schedule_pdf,
)


def main() -> None:
    out_dir = ROOT_DIR / "data" / "synthetic_demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "Synthetic_DPR_Report.pdf": build_dpr_report_pdf(),
        "Synthetic_Technical_Schedule.pdf": build_technical_schedule_pdf(),
        "Synthetic_GAD_Bridge_B12.pdf": build_gad_drawing_pdf(),
        "Synthetic_BOQ_Schedule.xlsx": build_boq_xlsx(),
        "Synthetic_Cost_Estimate.xlsx": build_cost_estimate_xlsx(),
    }
    for name, content in files.items():
        (out_dir / name).write_bytes(content)
    print(f"Generated {len(files)} synthetic demo DPR files in {out_dir}")


if __name__ == "__main__":
    main()
