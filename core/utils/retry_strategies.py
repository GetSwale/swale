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
        base_delay * (2 ** retry_count), capped at MAX_BACKOFF_CAP

    Attributes:
        base_delay: Base delay in seconds for first retry (default: 1)
        max_delay: Maximum backoff delay parameter (kept for API compatibility)
        MAX_BACKOFF_CAP: Hard cap on backoff value in seconds (default: 8)

    Example progression with default params:
        retry_count=0 → 1s (2^0 = 1)
        retry_count=1 → 2s (2^1 = 2)
        retry_count=2 → 4s (2^2 = 4)
        retry_count=3+ → 8s (capped at MAX_BACKOFF_CAP)
    """

    MAX_BACKOFF_CAP: int = 8

    def __init__(self, base_delay: int = 1, max_delay: int = 60) -> None:
        self.base_delay = base_delay
        self.max_delay = max_delay

    def calculate_backoff(self, retry_count: int) -> int:
        backoff = self.base_delay * (1 << retry_count)
        return min(backoff, self.MAX_BACKOFF_CAP)

    def should_retry(self, attempt: int, max_retries: int = 3) -> bool:
        return attempt < max_retries


class FixedBackoffStrategy:
    """Fixed backoff strategy for consistent retry delays.

    Uses a constant delay regardless of retry count.

    Attributes:
        fixed_delay: Constant delay in seconds (default: 5)
        FIXED_DELAY_SECONDS: Class attribute for default fixed delay value (default: 5)

    Use cases:
        - Predictable timing requirements
        - Testing scenarios requiring deterministic behavior
    """

    FIXED_DELAY_SECONDS: int = 5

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
