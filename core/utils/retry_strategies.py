"""Retry strategy implementations for pipeline retry mechanisms."""

from opencode_pipelines.core.interfaces import RetryStrategyProtocol


class DefaultRetryStrategy(RetryStrategyProtocol):
    """Default exponential backoff retry strategy.

    Implements RetryStrategyProtocol with exponential backoff formula:
    delay = 2^retry_count seconds (capped at maximum of 60 seconds).

    Attributes:
        base_delay: Base delay in seconds (default: 1)
        max_delay: Maximum delay cap in seconds (default: 60)
    """

    def __init__(self, base_delay: int = 1, max_delay: int = 60) -> None:
        """Initialize retry strategy with configurable delays.

        Args:
            base_delay: Base delay multiplier in seconds (default: 1 second)
            max_delay: Maximum delay cap in seconds (default: 60 seconds)
        """
        self.base_delay = base_delay
        self.max_delay = max_delay

    def calculate_backoff(self, retry_count: int) -> int:
        """Calculate backoff delay using exponential formula.

        Args:
            retry_count: Current retry attempt number (0-indexed)

        Returns:
            Backoff delay in seconds, capped at max_delay
        """
        delay = self.base_delay * (2**retry_count)
        return delay if delay < self.max_delay else self.max_delay

    def should_retry(self, attempt: int, max_retries: int) -> bool:
        """Determine if another retry attempt should be made.

        Args:
            attempt: Current attempt number (0-indexed)
            max_retries: Maximum allowed retries

        Returns:
            True if attempt < max_retries, False otherwise
        """
        return attempt < max_retries


class FixedBackoffStrategy(RetryStrategyProtocol):
    """Fixed delay retry strategy with constant backoff.

    Implements RetryStrategyProtocol with constant delay regardless of attempt number.
    Useful for scenarios where exponential growth is undesirable.

    Attributes:
        fixed_delay: Constant delay in seconds (e.g., 5 seconds)
    """

    def __init__(self, fixed_delay: int = 5) -> None:
        """Initialize retry strategy with constant delay.

        Args:
            fixed_delay: Fixed delay in seconds between retries (default: 5 seconds)
        """
        self.fixed_delay = fixed_delay

    def calculate_backoff(self, retry_count: int) -> int:
        """Calculate backoff delay using constant formula.

        Args:
            retry_count: Current retry attempt number (0-indexed) - ignored

        Returns:
            Backoff delay in seconds (constant value)
        """
        return self.fixed_delay

    def should_retry(self, attempt: int, max_retries: int) -> bool:
        """Determine if another retry attempt should be made.

        Args:
            attempt: Current attempt number (0-indexed)
            max_retries: Maximum allowed retries

        Returns:
            True if attempt < max_retries, False otherwise
        """
        return attempt < max_retries


class NoRetryStrategy(RetryStrategyProtocol):
    """Fail-fast retry strategy with no retries allowed.

    Implements RetryStrategyProtocol that always returns 0 backoff and False for should_retry().
    Useful for scenarios where immediate failure is preferred over retry attempts.

    Attributes:
        None (stateless class)
    """

    def calculate_backoff(self, retry_count: int) -> int:
        """Calculate backoff delay (always returns 0).

        Args:
            retry_count: Current retry attempt number (0-indexed) - ignored

        Returns:
            Always returns 0 seconds
        """
        return 0

    def should_retry(self, attempt: int, max_retries: int) -> bool:
        """Determine if another retry attempt should be made.

        Args:
            attempt: Current attempt number (0-indexed) - ignored
            max_retries: Maximum allowed retries - ignored

        Returns:
            Always returns False (no retries ever allowed)
        """
        return False
