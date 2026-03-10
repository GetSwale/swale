"""Injectable retry strategies for step state machine pattern."""

from typing import Protocol


class RetryStrategyProtocol(Protocol):
    """Protocol for configurable retry backoff logic.

    Defines the interface that all retry strategies must implement.
    See `06-step-state-machine-core-protocols.md` for full protocol definition.
    """

    def calculate_backoff(self, retry_count: int) -> int: ...

    def should_retry(self, attempt: int, max_retries: int) -> bool: ...


class DefaultRetryStrategy:
    """Default exponential backoff implementation.

    Uses exponential backoff with configurable parameters:
        base_delay * (2 ** retry_count), capped at max_delay

    Attributes:
        base_delay: Base delay in seconds for first retry (default: 1)
        max_delay: Maximum backoff delay in seconds (default: 60)

    Example progression with default params:
        retry_count=0 → 1s (1 * 2^0 = 1)
        retry_count=1 → 2s (1 * 2^1 = 2)
        retry_count=2 → 4s (1 * 2^2 = 4)
        retry_count=5+ → 60s (capped at max_delay)
    """

    def __init__(self, base_delay: int = 1, max_delay: int = 60) -> None:
        self.base_delay = base_delay
        self.max_delay = max_delay

    def calculate_backoff(self, retry_count: int) -> int:
        backoff = self.base_delay * (1 << retry_count)
        return backoff if backoff < self.max_delay else self.max_delay

    def should_retry(self, attempt: int, max_retries: int = 3) -> bool:
        return attempt < max_retries


class FixedBackoffStrategy:
    """Fixed backoff strategy for consistent retry delays.

    Uses a constant delay regardless of retry count.

    Attributes:
        fixed_delay: Constant delay in seconds (default: 5)

    Use cases:
        - Predictable timing requirements
        - Testing scenarios requiring deterministic behavior
    """

    def __init__(self, fixed_delay: int = 5) -> None:
        self.fixed_delay = fixed_delay

    def calculate_backoff(self, retry_count: int) -> int:
        return self.fixed_delay

    def should_retry(self, attempt: int, max_retries: int) -> bool:
        return attempt < max_retries


class NoRetryStrategy:
    """Fail-fast strategy with no retries.

    Useful for critical operations where immediate failure is preferred
    over retry attempts. This strategy always returns False from should_retry().

    Use cases:
        - Critical operations requiring immediate failure
        - Resource-constrained environments
        - External dependencies that cannot be retried safely
    """

    def calculate_backoff(self, retry_count: int) -> int:
        return 0

    def should_retry(self, attempt: int, max_retries: int = 3) -> bool:
        return False


__all__ = [
    "DefaultRetryStrategy",
    "FixedBackoffStrategy",
    "NoRetryStrategy",
]
