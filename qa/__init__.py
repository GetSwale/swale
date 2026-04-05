"""QA Pipeline - Automated PHP testing pipeline."""

from opencode_pipelines.qa.loop import (
    DefaultLoopStrategy,
    DrupalPlanLoopStrategy,
    LoopStrategyProtocol,
)
from opencode_pipelines.qa.orchestrate import run_file_pipeline as run_orchestrate
from opencode_pipelines.qa.orchestrate_file import run_pipeline

__all__ = [
    "DefaultLoopStrategy",
    "DrupalPlanLoopStrategy",
    "LoopStrategyProtocol",
    "run_file_pipeline",
    "run_pipeline",
]
