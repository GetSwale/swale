"""Validation gate functions and shared types.

See 05-validation-gates.md Section 2 for API specification.
"""

from pathlib import Path
from typing import Protocol

from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult


class VerificationGateProtocol(Protocol):
    """Protocol for all validation gates."""

    def __call__(
        self, blueprint_path: Path, target_dir: Path, *args: object, **kwargs: object
    ) -> GateResult: ...


__all__ = ["GateResult", "VerificationGateProtocol"]
