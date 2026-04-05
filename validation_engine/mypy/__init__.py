"""MyPy validation and acceptance criteria checking.

This module provides tools for tracking MyPy errors and validating
compliance with acceptance criteria AC-4.5.A through AC-4.5.T (20 checks).

Components:
- MypyErrorTracker: Parses MyPy output, generates structured reports
- MyPyAcceptanceCriteria: Implements all 20 AC checks with pass/fail/warning status

CLI Usage:
    python3 -m opencode_pipelines.validation_engine.mypy.acceptance_criteria

Usage:
    from opencode_pipelines.validation_engine.mypy.error_tracker import MypyErrorTracker

    tracker = MypyErrorTracker()
    exit_code, output = tracker.run_mypy(strict_mode=True)
    errors = tracker.parse_errors(output)
    report = tracker.generate_report("mypy_errors.md")
"""

from .acceptance_criteria import (
    AcceptanceCriteriaResults,
    CheckResult,
    CheckStatus,
    MyPyAcceptanceCriteria,
)
from .error_tracker import MypyErrorTracker

__all__ = [
    "AcceptanceCriteriaResults",
    "CheckResult",
    "CheckStatus",
    "MyPyAcceptanceCriteria",
    "MypyErrorTracker",
]
