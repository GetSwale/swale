# Pipeline Exception Classes

"""Infrastructure layer: Custom exceptions for pipeline control flow and error handling."""


class PipelineStop(Exception):
    """Base exception for pipeline termination signals.
    
    All pipeline-related exceptions that indicate a need to stop execution
    should inherit from this base class. This allows callers to catch all
    termination signals uniformly.
    
    Usage:
        try:
            await pipeline.execute()
        except PipelineStop as e:
            logger.info(f"Pipeline stopped: {e}")
    """


class HumanReviewRequired(PipelineStop):
    """Raised when manual human intervention is required before proceeding.
    
    This exception indicates that the pipeline has encountered a state where
    automated decision-making is insufficient, and a human reviewer must
    validate or modify the plan before continuing.
    
    Attributes:
        message: Human-readable explanation of why review is needed
        context: Optional additional context about the review requirement
    """


class MaxLoopsExceeded(PipelineStop):
    """Raised when the maximum allowed loop iterations have been reached.
    
    This exception is raised by LoopSequence when it exceeds the configured
    maximum number of iterations without achieving a stable state (ALL_PASSED).
    
    Attributes:
        max_loops: The maximum number of loops that was configured
        current_loop: The loop count at which the exception was raised
    """


class NonTestEditsDetected(PipelineStop):
    """Raised when unauthorized file changes are detected outside test files.
    
    This security gate ensures that only test files have been modified during
    the validation phase, preventing accidental or malicious code changes
    from being committed without review.
    
    Attributes:
        unexpected_files: List of non-test files that were modified
    """


class PreflightFailed(PipelineStop):
    """Raised when preflight validation checks fail before execution proceeds.
    
    This exception indicates that required conditions for safe execution
    have not been met, such as missing dependencies, invalid configuration,
    or failed environment checks.
    
    Attributes:
        message: Description of which preflight check failed
        details: Optional technical details about the failure
    """