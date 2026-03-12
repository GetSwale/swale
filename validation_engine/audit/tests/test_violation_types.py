#!/usr/bin/env python3
"""Tests for ViolationType enum and violation utilities."""

import pytest
from pathlib import Path

# Import from auditor module
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from opencode_pipelines.validation_engine.audit.violations import (
    ViolationType,
    VIOLATION_SEVERITY_MAP,
)


class TestViolationTypeEnum:
    """Test all 10 violation types are defined."""

    def test_all_10_violation_types_exist(self):
        """Verify all expected violation type constants exist."""
        # Existing types (5)
        assert hasattr(ViolationType, "MISSING_IMPLEMENTATION")
        assert hasattr(ViolationType, "FIELD_MISMATCH")
        assert hasattr(ViolationType, "MISSING_METHOD")
        assert hasattr(ViolationType, "CONTEXT_VIOLATION")
        assert hasattr(ViolationType, "PATTERN_REINVENTION")

        # New types (5) - to be added in this refactor
        assert hasattr(ViolationType, "IMPORT_ERROR")
        assert hasattr(ViolationType, "SIMILARITY_MATCH")
        assert hasattr(ViolationType, "PROTOCOL_VIOLATION")
        assert hasattr(ViolationType, "CONTEXT_ATTRIBUTE_ERROR")
        assert hasattr(ViolationType, "SRP_VIOLATION")

    def test_all_10_violation_types_in_enum(self):
        """Verify all types are present in the enum."""
        expected_types = [
            "MISSING_IMPLEMENTATION",
            "FIELD_MISMATCH",
            "MISSING_METHOD",
            "CONTEXT_VIOLATION",
            "PATTERN_REINVENTION",
            "IMPORT_ERROR",
            "SIMILARITY_MATCH",
            "PROTOCOL_VIOLATION",
            "CONTEXT_ATTRIBUTE_ERROR",
            "SRP_VIOLATION",
        ]

        for type_name in expected_types:
            assert type_name in [member.name for member in ViolationType]

    def test_enum_values_are_unique(self):
        """Verify each enum has a unique string value."""
        values = [member.value for member in ViolationType]
        assert len(values) == len(set(values)), "All enum values must be unique"


class TestViolationSeverityMap:
    """Test severity mapping dictionary."""

    def test_severity_map_exists(self):
        """Verify VIOLATION_SEVERITY_MAP is defined."""
        assert isinstance(VIOLATION_SEVERITY_MAP, dict)

    def test_all_violation_types_have_severity(self):
        """Verify every ViolationType has a severity mapping."""
        for violation_type in ViolationType:
            assert (
                violation_type in VIOLATION_SEVERITY_MAP
            ), f"{violation_type} missing from severity map"

    def test_import_error_is_critical(self):
        """IMPORT_ERROR should be CRITICAL severity."""
        assert VIOLATION_SEVERITY_MAP[ViolationType.IMPORT_ERROR] == "CRITICAL"

    def test_similarity_match_high_or_medium(self):
        """SIMILARITY_MATCH should be HIGH or MEDIUM (based on score)."""
        severity = VIOLATION_SEVERITY_MAP[ViolationType.SIMILARITY_MATCH]
        assert severity in ["HIGH", "MEDIUM"]

    def test_protocol_violation_is_high(self):
        """PROTOCOL_VIOLATION should be HIGH severity."""
        assert VIOLATION_SEVERITY_MAP[ViolationType.PROTOCOL_VIOLATION] == "HIGH"

    def test_context_attribute_error_is_critical(self):
        """CONTEXT_ATTRIBUTE_ERROR should be CRITICAL severity."""
        assert (
            VIOLATION_SEVERITY_MAP[ViolationType.CONTEXT_ATTRIBUTE_ERROR] == "CRITICAL"
        )

    def test_srp_violation_is_high(self):
        """SRP_VIOLATION should be HIGH severity."""
        assert VIOLATION_SEVERITY_MAP[ViolationType.SRP_VIOLATION] == "HIGH"

    def test_pattern_reinvention_varies_by_pattern(self):
        """PATTERN_REINVENTION may have different severities per pattern type."""
        # This will be validated when patterns are added to the map
        severity = VIOLATION_SEVERITY_MAP[ViolationType.PATTERN_REINVENTION]
        assert severity in ["HIGH", "MEDIUM", "LOW"]

    def test_existing_types_retain_severity(self):
        """Verify existing violation types still have their severities."""
        # These should match what the old auditor used
        assert VIOLATION_SEVERITY_MAP[ViolationType.MISSING_IMPLEMENTATION] == "HIGH"
        assert VIOLATION_SEVERITY_MAP[ViolationType.FIELD_MISMATCH] == "MEDIUM"
        assert VIOLATION_SEVERITY_MAP[ViolationType.MISSING_METHOD] == "HIGH"
        assert (
            VIOLATION_SEVERITY_MAP[ViolationType.CONTEXT_VIOLATION] in ["MEDIUM", "LOW"]
        )


class TestSeverityValues:
    """Test that severity values use standard levels."""

    VALID_SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}

    def test_all_severities_are_valid(self):
        """Verify all mapped severities are in valid set."""
        for violation_type, severity in VIOLATION_SEVERITY_MAP.items():
            assert (
                severity in self.VALID_SEVERITIES
            ), f"Invalid severity '{severity}' for {violation_type}"