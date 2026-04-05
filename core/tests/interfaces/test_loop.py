"""Tests for LoopStrategyProtocol."""

from __future__ import annotations

from opencode_pipelines.core.interfaces.loop import (
    LoopStrategyProtocol,
)


class TestLoopStrategyProtocolImport:
    """Verify protocol can be imported from core.interfaces.loop."""

    def test_protocol_import_succeeds(self) -> None:
        """Protocol must be importable from core.interfaces.loop."""
        assert LoopStrategyProtocol is not None

    def test_package_level_import(self) -> None:
        """LoopStrategyProtocol should still be importable from package level (protocol only)."""
        from opencode_pipelines.core.interfaces import LoopStrategyProtocol

        assert LoopStrategyProtocol is not None
