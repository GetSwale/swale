"""Auditor package - API-resilient specification compliance analysis."""

from .compliance_auditor import ComplianceAuditor
from .core_scanner import CoreModuleScanner, CoreClassInfo
from .violations import (
    Violation,
    ViolationType,
    SpecClassReference,
)

__all__ = [
    "ComplianceAuditor",
    "CoreModuleScanner",
    "CoreClassInfo",
    "Violation",
    "ViolationType",
    "SpecClassReference",
]