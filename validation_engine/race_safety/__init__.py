#!/usr/bin/env python3
"""Race safety validation module."""

from .race_condition_detector import DetectionResult, RaceConditionDetector
from .race_condition_detector import main as race_safety_main

__all__ = ["DetectionResult", "RaceConditionDetector", "main"]
