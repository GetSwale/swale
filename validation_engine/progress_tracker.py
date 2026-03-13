from datetime import datetime
import json
from pathlib import Path
from typing import TypedDict


class StepData(TypedDict, total=False):
    """Typed structure for step data"""

    key: str
    value: int | str | bool | None


class ProgressStep(StepData):
    """Complete step record with status and timestamp"""

    status: str
    timestamp: str
    data: StepData


class ProgressTracker:
    """Track execution progress and enable resumption"""

    PROGRESS_FILE = "validation_progress.json"

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.progress_file = project_root / self.PROGRESS_FILE

    def load_progress(self) -> dict[str, ProgressStep]:
        """Load previous progress state"""
        if not self.progress_file.exists():
            return {}

        try:
            content = self.progress_file.read_text()
            data = json.loads(content)
            if isinstance(data, dict):
                return data
            return {}
        except (json.JSONDecodeError, FileNotFoundError):
            return {}

    def save_step(
        self, step_name: str, status: str, data: StepData | None = None
    ) -> None:
        """Save progress after each major step"""
        progress = self.load_progress()

        progress[step_name] = {
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "data": data or {},
        }

        self.progress_file.write_text(json.dumps(progress, indent=2))

    def get_skippable_steps(self) -> list[str]:
        """Get steps that can be skipped if already completed"""
        progress = self.load_progress()

        return [
            step for step, data in progress.items() if data.get("status") == "completed"
        ]

    def cleanup(self) -> None:
        """Remove progress file after successful completion"""
        if self.progress_file.exists():
            self.progress_file.unlink()
