#!/usr/bin/env python3
"""Violation types and patterns for spec compliance auditing."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SpecClassReference:
    """A class reference found in a spec file.
    
    API RESILIENCE: Generic structure that does not hardcode any specific class names.
    Captures references dynamically from spec parsing.
    """

    class_name: str
    file_path: str
    line_number: int
    import_statement: str | None = None
    usage_context: str = ""  # "import", "inheritance", "type_hint", etc.


from enum import Enum


class ViolationType(Enum):
    """Types of spec compliance violations.

    This enum defines all violation types detectable by the joint detection system,
    supporting both Python (.py) and Markdown (.md) specification files.

    Existing types (5):
        MISSING_IMPLEMENTATION - Protocol has no implementations
        FIELD_MISMATCH - Pipeline missing metadata fields
        MISSING_METHOD - Pipeline missing required 'run' method
        CONTEXT_VIOLATION - Context class issues
        PATTERN_REINVENTION - Manual loops, checkpointing, gating logic

    New types for joint detection (5):
        IMPORT_ERROR - Class referenced but doesn't exist in core (CRITICAL)
        SIMILARITY_MATCH - Similar class suggestions when reference not found (HIGH/MEDIUM)
        PROTOCOL_VIOLATION - Concrete class used instead of Protocol (HIGH)
        CONTEXT_ATTRIBUTE_ERROR - Invalid context field access (CRITICAL)
        SRP_VIOLATION - Classes with too many methods (>5 threshold) (HIGH)
    """

    MISSING_IMPLEMENTATION = "MISSING_IMPLEMENTATION"
    FIELD_MISMATCH = "FIELD_MISMATCH"
    MISSING_METHOD = "MISSING_METHOD"
    CONTEXT_VIOLATION = "CONTEXT_VIOLATION"
    PATTERN_REINVENTION = "PATTERN_REINVENTION"

    IMPORT_ERROR = "IMPORT_ERROR"
    SIMILARITY_MATCH = "SIMILARITY_MATCH"
    PROTOCOL_VIOLATION = "PROTOCOL_VIOLATION"
    CONTEXT_ATTRIBUTE_ERROR = "CONTEXT_ATTRIBUTE_ERROR"
    SRP_VIOLATION = "SRP_VIOLATION"


# Severity mapping for all violation types
VIOLATION_SEVERITY_MAP: dict[ViolationType, str] = {
    ViolationType.MISSING_IMPLEMENTATION: "HIGH",
    ViolationType.FIELD_MISMATCH: "MEDIUM",
    ViolationType.MISSING_METHOD: "HIGH",
    ViolationType.CONTEXT_VIOLATION: "MEDIUM",
    ViolationType.PATTERN_REINVENTION: "MEDIUM",
    ViolationType.IMPORT_ERROR: "CRITICAL",
    ViolationType.SIMILARITY_MATCH: "HIGH",
    ViolationType.PROTOCOL_VIOLATION: "HIGH",
    ViolationType.CONTEXT_ATTRIBUTE_ERROR: "CRITICAL",
    ViolationType.SRP_VIOLATION: "HIGH",
}


# Violation dataclass for structured reporting
@dataclass
class Violation:
    """A spec compliance violation."""

    violation_type: ViolationType
    message: str
    class_name: str | None = None
    file_path: str | None = None
    line_number: int | None = None
    severity: str = "HIGH"


# Pattern reinvention patterns with line tracking
PATTERN_REINVENTION_PATTERNS: list[dict[str, Any]] = [
    {
        "name": "manual_loop_iteration",
        "regex": r"for\s+\w+\s+in\s+(?:subtasks|blueprints|files|items|steps)\s*:",
        "severity": "LOW",  # Changed from HIGH - normal iteration in framework code is acceptable
        "core_alternative": "Use LoopExecutionStrategy[T] + PipelineExecutor[T]",
    },
    {
        "name": "manual_checkpoint_save",
        "regex": r"checkpoint.*\.save\(|CheckpointManager\(.*\)\.save",
        "severity": "LOW",  # Changed from MEDIUM - framework implementations may use direct checkpoint calls
        "core_alternative": "Use CheckpointMiddleware[T] with before_step/after_step hooks",
    },
    {
        "name": "manual_checkpoint_load", 
        "regex": r"checkpoint.*\.load\(|CheckpointManager\(.*\)\.load",
        "severity": "MEDIUM",
        "core_alternative": "CheckpointMiddleware[T] handles persistence automatically",
    },
    {
        "name": "manual_gating_check",
        "regex": r"is_completed\(|should_skip\(|skip_if_completed|resume_from",
        "severity": "HIGH",
        "core_alternative": "Use GatingManagerProtocol.should_skip_step()",
    },
    {
        "name": "separate_result_object",
        "regex": r"return\s+StepResult\(|->\s*StepResult|StepResult\(success=",
        "severity": "LOW",  # Changed from MEDIUM - framework may use Result objects in specific contexts
        "core_alternative": "Return modified PipelineContext[T] instead of separate Result object",
    },
    {
        "name": "hardcoded_retry_logic",
        "regex": r"2\s*\*\s*retry_count|exponential.*backoff|\*\s*retry_count",
        "severity": "LOW",  # Changed from MEDIUM - retry strategies may have custom logic
        "core_alternative": "Use StrategyRegistry for configurable retry strategies",
    },
    {
        "name": "manual_error_handling",
        "regex": r"except\s+Exception\b|except\s+\w+Error\b",
        "severity": "LOW",
        "core_alternative": "Use specific exception types or Middleware error handling",
    },
    {
        "name": "inline_condition_checks",
        "regex": r"if\s+[a-z_]+and\s+[a-z_]+:|if\s+\w+and\s+\w+",
        "severity": "LOW",
        "core_alternative": "Use GatingManagerProtocol for complex condition checks",
    },
]

__all__ = ["Violation", "ViolationType", "SpecClassReference", "VIOLATION_SEVERITY_MAP"]