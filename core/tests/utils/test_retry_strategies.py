"""Tests for retry strategy implementations."""


def test_default_retry_strategy_exponential_backoff() -> None:
    """AC-06.3.A: DefaultRetryStrategy implements exponential backoff formula."""
    from opencode_pipelines.core.utils.retry_strategies import DefaultRetryStrategy

    strategy = DefaultRetryStrategy(base_delay=1, max_delay=60)
    assert strategy.calculate_backoff(0) == 1  # 2^0 = 1
    assert strategy.calculate_backoff(1) == 2  # 2^1 = 2
    assert strategy.calculate_backoff(2) == 4  # 2^2 = 4
    assert strategy.calculate_backoff(3) == 8  # Capped at MAX_BACKOFF_CAP (8)


def test_fixed_backoff_strategy_constant() -> None:
    """AC-06.3.B: FixedBackoffStrategy returns constant delay."""
    from opencode_pipelines.core.utils.retry_strategies import FixedBackoffStrategy

    strategy = FixedBackoffStrategy(fixed_delay=10)
    assert strategy.calculate_backoff(0) == 10
    assert strategy.calculate_backoff(5) == 10  # Always same value
    assert strategy.calculate_backoff(99) == 10


def test_no_retry_strategy_fail_fast() -> None:
    """AC-06.3.C: NoRetryStrategy always returns 0 backoff and False for should_retry."""
    from opencode_pipelines.core.utils.retry_strategies import NoRetryStrategy

    strategy = NoRetryStrategy()
    assert strategy.calculate_backoff(0) == 0
    assert strategy.calculate_backoff(999) == 0
    assert strategy.should_retry(0, 10) is False
    assert strategy.should_retry(999, 1000) is False


def test_all_strategies_conform_to_protocol() -> None:
    """AC-06.3.D: All strategies implement RetryStrategyProtocol."""
    from opencode_pipelines.core.interfaces import RetryStrategyProtocol

    from opencode_pipelines.core.utils.retry_strategies import (
        DefaultRetryStrategy,
        FixedBackoffStrategy,
        NoRetryStrategy,
    )

    assert isinstance(DefaultRetryStrategy(), RetryStrategyProtocol) is True
    assert isinstance(FixedBackoffStrategy(10), RetryStrategyProtocol) is True
    assert isinstance(NoRetryStrategy(), RetryStrategyProtocol) is True


def test_should_retry_logic() -> None:
    """AC-06.3.F: should_retry returns correct values based on attempt/max_retries."""
    from opencode_pipelines.core.utils.retry_strategies import (
        DefaultRetryStrategy,
        NoRetryStrategy,
    )

    strategy = DefaultRetryStrategy()
    assert strategy.should_retry(0, 3) is True  # 0 < 3 -> retry allowed
    assert strategy.should_retry(2, 3) is True  # 2 < 3 -> retry allowed
    assert strategy.should_retry(3, 3) is False  # 3 >= 3 -> no more retries

    no_retry = NoRetryStrategy()
    assert no_retry.should_retry(0, 10) is False  # Never retry


def test_default_retry_strategy_custom_delays() -> None:
    """AC-06.3.A: DefaultRetryStrategy respects custom base_delay and MAX_BACKOFF_CAP."""
    from opencode_pipelines.core.utils.retry_strategies import DefaultRetryStrategy

    strategy = DefaultRetryStrategy(base_delay=2, max_delay=100)
    assert strategy.calculate_backoff(0) == 2  # 2 * 2^0 = 2
    assert strategy.calculate_backoff(1) == 4  # 2 * 2^1 = 4
    assert strategy.calculate_backoff(2) == 8  # Capped at MAX_BACKOFF_CAP (8), not 64


def test_fixed_backoff_strategy_default_delay() -> None:
    """AC-06.3.B: FixedBackoffStrategy uses default delay of 5 seconds."""
    from opencode_pipelines.core.utils.retry_strategies import FixedBackoffStrategy

    strategy = FixedBackoffStrategy()
    assert strategy.calculate_backoff(0) == 5
    assert strategy.calculate_backoff(100) == 5


def test_no_retry_strategy_stateless() -> None:
    """AC-06.3.C: NoRetryStrategy is stateless and consistent."""
    from opencode_pipelines.core.utils.retry_strategies import NoRetryStrategy

    strategy = NoRetryStrategy()
    # Multiple calls should return same values (no internal state)
    for _ in range(10):
        assert strategy.calculate_backoff(5) == 0
        assert strategy.should_retry(1, 2) is False