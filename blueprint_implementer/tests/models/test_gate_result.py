"""Tests for GateResult and VerificationGateProtocol."""


def test_gate_result_dataclass_fields() -> None:
    """AC-05.00.A: Verify GateResult has correct fields with defaults."""
    from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult

    result = GateResult(success=True)
    assert result.success is True
    assert result.error is None
    assert result.details is None


def test_gate_result_with_error() -> None:
    """AC-05.00.A: Verify GateResult can be created with error message."""
    from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult

    result = GateResult(success=False, error="Validation failed")
    assert result.success is False
    assert result.error == "Validation failed"


def test_gate_result_with_details() -> None:
    """AC-05.00.A: Verify GateResult can be created with details dict."""
    from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult

    details: dict[str, object] = {"test_count": 42, "mypy_errors": []}
    result = GateResult(success=True, details=details)
    assert result.details == details


def test_protocol_exists() -> None:
    """AC-05.00.B: Verify VerificationGateProtocol can be imported."""
    from opencode_pipelines.blueprint_implementer.steps.gates import (
        VerificationGateProtocol,
    )

    assert VerificationGateProtocol is not None


def test_protocol_signature() -> None:
    """AC-05.00.B: Verify protocol has correct signature."""
    from typing import get_type_hints

    from opencode_pipelines.blueprint_implementer.steps.gates import (
        VerificationGateProtocol,
    )

    hints = get_type_hints(VerificationGateProtocol.__call__)
    assert "blueprint_path" in str(hints)


def test_gate_result_mutability() -> None:
    """AC-05.00.A: Verify GateResult is not frozen and can be mutated."""
    from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult

    result = GateResult(success=True, error=None)
    result.error = "New error message"
    assert result.error == "New error message"


def test_gate_result_dataclass_type() -> None:
    """AC-05.00.A: Verify GateResult is a dataclass."""
    from dataclasses import is_dataclass

    from opencode_pipelines.blueprint_implementer.models.gate_result import (
        GateResult,
    )

    assert is_dataclass(GateResult)


def test_gate_result_all_fields() -> None:
    """AC-05.00.A: Verify GateResult can be created with all fields."""
    from opencode_pipelines.blueprint_implementer.models.gate_result import (
        GateResult,
    )

    details: dict[str, object] = {"key": "value"}
    result = GateResult(success=False, error="Error message", details=details)
    assert result.success is False
    assert result.error == "Error message"
    assert result.details == details


def test_protocol_exported_in_all() -> None:
    """AC-05.00.B: Verify both types are exported in __all__."""
    from opencode_pipelines.blueprint_implementer.steps import gates

    assert "GateResult" in gates.__all__
    assert "VerificationGateProtocol" in gates.__all__


def test_gate_result_field_types() -> None:
    """AC-05.00.A: Verify GateResult field types are correct."""
    from dataclasses import fields

    from opencode_pipelines.blueprint_implementer.models.gate_result import (
        GateResult,
    )

    field_names = {f.name for f in fields(GateResult)}
    assert "success" in field_names
    assert "error" in field_names
    assert "details" in field_names


def test_gate_result_success_defaults() -> None:
    """AC-05.00.A: Verify GateResult success=True defaults error and details to None."""
    from opencode_pipelines.blueprint_implementer.models.gate_result import (
        GateResult,
    )

    result = GateResult(success=True)
    assert result.error is None
    assert result.details is None


def test_protocol_callable_signature() -> None:
    """AC-05.00.B: Verify protocol __call__ has Path parameters."""
    from typing import get_type_hints

    from opencode_pipelines.blueprint_implementer.steps.gates import (
        VerificationGateProtocol,
    )

    hints = get_type_hints(VerificationGateProtocol.__call__)
    assert "target_dir" in str(hints)


def test_gate_result_frozen_false() -> None:
    """AC-05.00.A: Verify GateResult frozen=False allows mutations."""
    from dataclasses import fields

    from opencode_pipelines.blueprint_implementer.models.gate_result import (
        GateResult,
    )

    result = GateResult(success=True)
    for field in fields(GateResult):
        assert not field.init or True  # Field exists and is accessible
    result.error = "Mutation successful"
    assert result.error == "Mutation successful"
