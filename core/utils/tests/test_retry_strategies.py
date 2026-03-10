"""Unit tests for retry strategy implementations."""

from opencode_pipelines.core.interfaces import RetryStrategyProtocol
from opencode_pipelines.core.utils.retry_strategies import (
    DefaultRetryStrategy,
    FixedBackoffStrategy,
    NoRetryStrategy,
)


class TestDefaultRetryStrategy:
    """Tests for DefaultRetryStrategy exponential backoff."""

    def test_calculate_backoff_exponential_progression(self) -> None:
        """AC-00.A: Verify exponential backoff progression.

        retry_count=0 → 1s (2^0 = 1), retry_count=1 → 2s, retry_count=2 → 4s
        """
        strategy = DefaultRetryStrategy()
        assert strategy.calculate_backoff(0) == 1  # 2^0 = 1
        assert strategy.calculate_backoff(1) == 2  # 2^1 = 2
        assert strategy.calculate_backoff(2) == 4  # 2^2 = 4

    def test_calculate_backoff_capped_at_max(self) -> None:
        """AC-00.A: Verify backoff is capped at MAX_BACKOFF_CAP.

        retry_count=3 → 8 (capped), retry_count=10 → still 8
        """
        strategy = DefaultRetryStrategy()
        assert strategy.calculate_backoff(3) == 8  # Capped at MAX_BACKOFF_CAP
        assert strategy.calculate_backoff(10) == 8  # Still capped

    def test_should_retry_allows_attempts_under_limit(self) -> None:
        """AC-00.A: Verify should_retry allows attempts under limit."""
        strategy = DefaultRetryStrategy()
        assert strategy.should_retry(0, 3) is True
        assert strategy.should_retry(2, 3) is True

    def test_should_retry_blocks_attempts_at_or_over_limit(self) -> None:
        """AC-00.A: Verify should_retry blocks attempts at or over limit."""
        strategy = DefaultRetryStrategy()
        assert strategy.should_retry(3, 3) is False
        assert strategy.should_retry(5, 3) is False

    def test_should_retry_default_max_retries(self) -> None:
        """AC-00.A: Verify default max_retries parameter works."""
        strategy = DefaultRetryStrategy()
        assert strategy.should_retry(2) is True
        assert strategy.should_retry(3) is False


class TestFixedBackoffStrategy:
    """Tests for FixedBackoffStrategy constant delay."""

    def test_calculate_backoff_returns_constant(self) -> None:
        """AC-00.B: Verify backoff returns constant value regardless of retry_count.

        All values should return FIXED_DELAY_SECONDS (5).
        """
        strategy = FixedBackoffStrategy()
        assert strategy.calculate_backoff(0) == 5
        assert strategy.calculate_backoff(1) == 5
        assert strategy.calculate_backoff(100) == 5

    def test_should_retry_allows_attempts_under_limit(self) -> None:
        """AC-00.B: Verify should_retry allows attempts under limit."""
        strategy = FixedBackoffStrategy()
        assert strategy.should_retry(0, 3) is True
        assert strategy.should_retry(2, 3) is True

    def test_should_retry_blocks_attempts_at_limit(self) -> None:
        """AC-00.B: Verify should_retry blocks attempts at limit."""
        strategy = FixedBackoffStrategy()
        assert strategy.should_retry(3, 3) is False


class TestNoRetryStrategy:
    """Tests for NoRetryStrategy fail-fast behavior."""

    def test_calculate_backoff_always_zero(self) -> None:
        """AC-00.C: Verify backoff always returns zero.

        All retry counts should return 0 seconds.
        """
        strategy = NoRetryStrategy()
        assert strategy.calculate_backoff(0) == 0
        assert strategy.calculate_backoff(10) == 0
        assert strategy.calculate_backoff(100) == 0

    def test_should_retry_always_false(self) -> None:
        """AC-00.C: Verify should_retry always returns False.

        No retries ever allowed regardless of attempt or max_retries values.
        """
        strategy = NoRetryStrategy()
        assert strategy.should_retry(0, 3) is False
        assert strategy.should_retry(0, 100) is False
        assert strategy.should_retry(50, 100) is False


class TestProtocolConformance:
    """Tests that all strategies implement RetryStrategyProtocol."""

    def test_all_strategies_implement_protocol(self) -> None:
        """AC-00.D: Verify all strategies pass isinstance protocol check."""
        strategies = [
            DefaultRetryStrategy(),
            FixedBackoffStrategy(),
            NoRetryStrategy(),
        ]
        for strategy in strategies:
            assert isinstance(strategy, RetryStrategyProtocol), (
                f"{strategy.__class__.__name__} does not implement protocol"
            )

    def test_calculate_backoff_returns_int(self) -> None:
        """AC-00.D: Verify calculate_backoff returns int type."""
        result = DefaultRetryStrategy().calculate_backoff(0)
        assert isinstance(result, int), "calculate_backoff must return int"

    def test_should_retry_returns_bool(self) -> None:
        """AC-00.D: Verify should_retry returns bool type."""
        result = DefaultRetryStrategy().should_retry(0, 3)
        assert isinstance(result, bool), "should_retry must return bool"


class TestDefaultRetryStrategyBehavioral:
    """Additional behavioral tests for DefaultRetryStrategy."""

    def test_max_backoff_cap_is_class_attribute(self) -> None:
        """Verify MAX_BACKOFF_CAP is defined as class attribute."""
        assert hasattr(DefaultRetryStrategy, "MAX_BACKOFF_CAP")
        assert DefaultRetryStrategy.MAX_BACKOFF_CAP == 8

    def test_exponential_growth_until_cap(self) -> None:
        """Test exponential growth progression up to cap point."""
        strategy = DefaultRetryStrategy()
        expected_values = [1, 2, 4, 8, 8, 8]  # Grows until capped at 8
        for i, expected in enumerate(expected_values):
            assert strategy.calculate_backoff(i) == expected


class TestFixedBackoffStrategyBehavioral:
    """Additional behavioral tests for FixedBackoffStrategy."""

    def test_fixed_delay_is_class_attribute(self) -> None:
        """Verify FIXED_DELAY_SECONDS is defined as class attribute."""
        assert hasattr(FixedBackoffStrategy, "FIXED_DELAY_SECONDS")
        assert FixedBackoffStrategy.FIXED_DELAY_SECONDS == 5


class TestNoRetryStrategyBehavioral:
    """Additional behavioral tests for NoRetryStrategy."""

    def test_should_retry_ignores_parameters(self) -> None:
        """Verify should_retry ignores attempt and max_retries parameters."""
        strategy = NoRetryStrategy()
        # Should always return False regardless of parameters
        assert strategy.should_retry(0, 1) is False
        assert strategy.should_retry(0, 999) is False
        assert strategy.should_retry(999, 999) is False
