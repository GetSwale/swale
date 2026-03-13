#!/usr/bin/env python3
"""Race safety validation module."""

from .race_condition_detector import RaceConditionDetector, DetectionResult, main as race_safety_main

__all__ = ['RaceConditionDetector', 'DetectionResult', 'main']