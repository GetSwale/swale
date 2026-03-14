"""Tests for LoopStrategyProtocol and implementations."""

from __future__ import annotations

from opencode_pipelines.core.interfaces.loop import (
    DefaultLoopStrategy,
    DrupalPlanLoopStrategy,
    LoopStrategyProtocol,
)


class TestLoopStrategyProtocolImport:
    """AC-E-01.A: Verify protocol can be imported."""

    def test_protocol_import_succeeds(self) -> None:
        """AC-E-01.A: Protocol must be importable."""
        assert LoopStrategyProtocol is not None


class TestDefaultLoopStrategyImplementsProtocol:
    """AC-E-02.B: Verify DefaultLoopStrategy implements protocol correctly."""

    def test_default_strategy_implements_protocol(self) -> None:
        """DefaultLoopStrategy must implement LoopStrategyProtocol."""
        strategy = DefaultLoopStrategy()
        assert isinstance(strategy, LoopStrategyProtocol)


class TestDefaultLoopStrategyCorrectDefaults:
    """AC-E-02.B: Verify default values are backward-compatible."""

    def test_default_tactical_max_loops(self) -> None:
        """Default tactical max should be 3."""
        strategy = DefaultLoopStrategy()
        assert strategy.get_tactical_max_loops(None) == 3

    def test_default_strategic_max_loops(self) -> None:
        """Default strategic max should be 2."""
        strategy = DefaultLoopStrategy()
        assert strategy.get_strategic_max_loops(None) == 2


class TestDrupalPlanLoopStrategy:
    """Test custom Drupal plan loop strategy implementation."""

    def test_default_tactical_returns_3(self) -> None:
        """Default tactical max should be 3 for non-drupal_large plans."""
        strategy = DrupalPlanLoopStrategy()
        assert strategy.get_tactical_max_loops(None) == 3

    def test_drupal_large_tactical_returns_5(self) -> None:
        """Drupal large plans should get 5 tactical loops."""
        strategy = DrupalPlanLoopStrategy()

        mock_metadata = type("MockMetadata", (), {})()
        mock_metadata.plan_type = "drupal_large"
        mock_ctx = type("MockCtx", (), {"metadata": mock_metadata})()
        assert strategy.get_tactical_max_loops(mock_ctx) == 5

    def test_default_strategic_returns_2(self) -> None:
        """Default strategic max should be 2 for non-high complexity plans."""
        strategy = DrupalPlanLoopStrategy()
        assert strategy.get_strategic_max_loops(None) == 2

    def test_high_complexity_strategic_returns_4(self) -> None:
        """High complexity plans should get 4 strategic loops."""
        strategy = DrupalPlanLoopStrategy()

        mock_metadata = type("MockMetadata", (), {})()
        mock_metadata.complexity = "high"
        mock_ctx = type("MockCtx", (), {"metadata": mock_metadata})()
        assert strategy.get_strategic_max_loops(mock_ctx) == 4


class TestPackageReexports:
    """Verify package-level re-exports work correctly."""

    def test_package_imports_loop_strategy_protocol(self) -> None:
        """AC-E-01.A: LoopStrategyProtocol must be importable from package level."""
        from opencode_pipelines.core.interfaces import LoopStrategyProtocol  # noqa: F401

        assert LoopStrategyProtocol is not None

    def test_package_imports_default_loop_strategy(self) -> None:
        """DefaultLoopStrategy must be importable from package level."""
        from opencode_pipelines.core.interfaces import DefaultLoopStrategy  # noqa: F401

        assert DefaultLoopStrategy is not None