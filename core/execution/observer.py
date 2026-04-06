"""Execution observer protocol for pre/post-step observation.

Specification: 02.04.21_execution-observer.md

This module defines the ExecutionObserver protocol — a hook that enables
the executor to delegate pre/post-step observation to an external
implementation without introducing infrastructure dependencies into the
core execution layer.

Types defined here (see spec for full definitions):
- ObservationHandle: frozen dataclass (active, state)
- ExecutionObserver[T]: Protocol with before_step() and after_step()

This is a stub. Implementation reserved for roadmap execution.
"""
