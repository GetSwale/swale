#!/usr/bin/env python3
"""Deprecated: MyPyErrorTracker moved to validation_engine.mypy.error_tracker.

This file is deprecated. Use:
    from opencode_pipelines.validation_engine.mypy.error_tracker import MypyErrorTracker

The migration to unified validation_engine package is complete.
"""

from opencode_pipelines.validation_engine.mypy.error_tracker import (
    MypyErrorTracker as _MypyErrorTracker,
)

MypyErrorTracker = _MypyErrorTracker
