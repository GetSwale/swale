"""Auditor package - API-resilient specification compliance analysis."""

from .compliance_auditor import ComplianceAuditor
from .core_scanner import CoreClassInfo, CoreModuleScanner
from .violations import (
    SpecClassReference,
    Violation,
    ViolationType,
)

__all__ = [
    "ComplianceAuditor",
    "CoreClassInfo",
    "CoreModuleScanner",
    "SpecClassReference",
    "Violation",
    "ViolationType",
]
