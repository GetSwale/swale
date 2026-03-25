"""Test fixtures with explicit dependency injection patterns."""

from collections.abc import Generator
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
import shutil
import tempfile
from typing import TYPE_CHECKING, TypeVar

import pytest

from opencode_pipelines.core.models.models import PipelineContext
from opencode_pipelines.core.steps.fn import FnStep

if TYPE_CHECKING:
    from opencode_pipelines.core.models.error import Error

from opencode_pipelines.core.checkpoint import StateCheckpoint
from opencode_pipelines.core.interfaces import (
    CommandRunnerProtocol,
    GatingManagerProtocol,
)
from opencode_pipelines.core.models.models import (
    ImplementationStatus,
    PipelineMetadata,
    PlanStatus,
    ValidationStatus,
)
from opencode_pipelines.core.utils.backup_manager import BackupManager

T = TypeVar("T")
M = TypeVar("M", bound=PipelineMetadata)


def get_int_field(ctx: PipelineContext[T], key: str, default: int = 0) -> int:
    """Typed accessor for int fields in dynamic_fields.

    Safely extracts int values from dynamic_fields without needing cast().
    This is the preferred pattern for test code accessing known integer fields.

    Args:
        ctx: PipelineContext instance (generic over any metadata type)
        key: Field name to retrieve
        default: Default value if key not found or not an int

    Returns:
        Integer value from dynamic_fields, or default if not found/invalid
    """
    value = ctx.dynamic_fields.get(key, default)
    if isinstance(value, int):
        return value
    # Handle case where value might be stored as string
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return default
    return default


def get_str_field(ctx: PipelineContext[T], key: str, default: str = "") -> str:
    """Typed accessor for str fields in dynamic_fields.

    Safely extracts str values from dynamic_fields without needing cast().

    Args:
        ctx: PipelineContext instance (generic over any metadata type)
        key: Field name to retrieve
        default: Default value if key not found or not a str

    Returns:
        String value from dynamic_fields, or default if not found/invalid
    """
    value = ctx.dynamic_fields.get(key, default)
    return value if isinstance(value, str) else default


def get_dict_from_checkpoint(data: dict[str, object], key: str) -> dict[str, object]:
    """Safely extract a dict from checkpoint serialization data.

    StateCheckpoint.to_dict() returns dict[str, object], so nested dicts
    need explicit type guards before indexing.

    Args:
        data: Checkpoint dict from to_dict()
        key: Key to extract (e.g., "context", "metadata")

    Returns:
        Nested dict value if present and is a dict, otherwise empty dict
    """
    value = data.get(key, {})
    return value if isinstance(value, dict) else {}


@dataclass(frozen=False)
class MetadataFixture(PipelineMetadata):
    __test__ = False

    """Test metadata extending the core platform base class.

    Demonstrates decoupled architecture: tests extend PipelineMetadata from core,
    same as QA does. No domain leakage - both use the same base class from core.

    Sync Requirement:
    -----------------
    This class MUST be kept structurally in sync with QAMetadata in the QA domain
    to ensure the core platform's checkpointing and rehydration logic is tested
    against realistic "heavy" metadata objects.

    Attributes:
        plan_status: Plan approval status (inherited from PipelineMetadata)
        implementation_status: Implementation progress status (inherited)
        validation_status: Test validation progress status (inherited)
        strategic_iteration: Current strategic loop number (inherited)
        tactical_iteration: Current tactical loop number (inherited)
        strategic_max_loops: Maximum strategic iterations allowed (inherited)
        tactical_max_loops: Maximum tactical iterations allowed (inherited)
        php_file: PHP file path (test-specific)
        rel_path: Relative path to PHP file (test-specific)
        rel_noext: Relative path without extension (test-specific)
        test_exit_code: Last test run exit code (test-specific)
        error_history: List of errors encountered during execution (Phase 0 addition)
        last_error: Most recent error from step execution (Phase 0 addition)
    """
    # Test-specific fields for core pipeline testing
    php_file: Path | None = None
    rel_path: str | None = None
    rel_noext: str | None = None
    test_exit_code: int | None = None

    # Phase 0: Error tracking fields (inherited from Metadata)
    error_history: list["Error"] = field(default_factory=list)
    last_error: "Error | None" = None

    def rehydrate_from_dict(self, data: dict[str, object]) -> None:
        """Restore domain-specific fields from checkpoint data.

        This method is called by PipelineContext._rehydrate_from_checkpoint()
        to restore domain-specific state after loading a checkpoint.

        Args:
            data: Dictionary containing checkpoint context data with
                  php_file, rel_path, test_exit_code, etc.
        """
        if "metadata" in data and isinstance(data["metadata"], dict):
            data = data["metadata"]

        php_file_val = data.get("php_file")
        # SUPPRESS: External checkpoint data has no type info - cast needed after isinstance guard
        self.php_file = (
            Path(php_file_val)
            if php_file_val is not None and isinstance(php_file_val, str)
            else None
        )

        rel_path_val = data.get("rel_path")
        self.rel_path = rel_path_val if isinstance(rel_path_val, str) else None

        rel_noext_val = data.get("rel_noext")
        self.rel_noext = rel_noext_val if isinstance(rel_noext_val, str) else None

        test_exit_code_val = data.get("test_exit_code")
        self.test_exit_code = (
            int(test_exit_code_val)
            if test_exit_code_val is not None
            and isinstance(test_exit_code_val, int | str)
            else None
        )

        plan_status_val = data.get("plan_status", PlanStatus.DRAFT)
        self.plan_status = (
            PlanStatus(plan_status_val)
            if isinstance(plan_status_val, PlanStatus | str)
            else PlanStatus.DRAFT
        )

        impl_status_val = data.get(
            "implementation_status", ImplementationStatus.NOT_STARTED
        )
        self.implementation_status = (
            ImplementationStatus(impl_status_val)
            if isinstance(impl_status_val, ImplementationStatus | str)
            else ImplementationStatus.NOT_STARTED
        )

        val_status_val = data.get("validation_status", ValidationStatus.NOT_STARTED)
        self.validation_status = (
            ValidationStatus(val_status_val)
            if isinstance(val_status_val, ValidationStatus | str)
            else ValidationStatus.NOT_STARTED
        )

        plan_status_val = data.get("plan_status", PlanStatus.DRAFT)
        self.plan_status = (
            PlanStatus(plan_status_val)
            if isinstance(plan_status_val, PlanStatus | str)
            else PlanStatus.DRAFT
        )

        impl_status_val = data.get(
            "implementation_status", ImplementationStatus.NOT_STARTED
        )
        self.implementation_status = (
            ImplementationStatus(impl_status_val)
            if isinstance(impl_status_val, ImplementationStatus | str)
            else ImplementationStatus.NOT_STARTED
        )

        val_status_val = data.get("validation_status", ValidationStatus.NOT_STARTED)
        self.validation_status = (
            ValidationStatus(val_status_val)
            if isinstance(val_status_val, ValidationStatus | str)
            else ValidationStatus.NOT_STARTED
        )


class MockCommandRunner:
    """Mock CommandRunnerProtocol implementation for testing.

    Provides deterministic behavior for command execution tests.
    Implements the full CommandRunnerProtocol interface with slots.

    Usage:
        >>> runner = MockCommandRunner()
        >>> runner.register_capture(["php", "test.php"], exit_code=0)
        >>> ec, out = runner.run_captured(["php", "test.php"])
    """

    __slots__ = ("calls", "oc_run_path", "project_root", "return_codes")

    def __init__(
        self, project_root: Path | None = None, oc_run_path: Path | None = None
    ) -> None:
        self.calls: list[str] = []
        self.return_codes: dict[str, str | int] = {}
        self.project_root: Path = project_root or Path("/fake/project/root")
        self.oc_run_path: Path = (
            oc_run_path or self.project_root / ".opencode/bin/oc-run.sh"
        )

    def register_capture(
        self, cmd: list[str], stdout: str = "", exit_code: int = 0
    ) -> None:
        """Helper to register return values for run_captured."""
        cmd_key = cmd[0]
        if cmd_key == "python3" and "-m" in cmd:
            idx = cmd.index("-m")
            if len(cmd) > idx + 1:
                cmd_key = cmd[idx + 1]
        self.return_codes[cmd_key] = exit_code
        self.return_codes[f"{cmd_key}:stdout"] = stdout

    def register_ddev_exit(self, cmd: list[str], exit_code: int) -> None:
        """Helper to register return values for run_ddev."""
        self.return_codes["ddev"] = exit_code

    def run(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int:
        """Execute command and track calls."""
        self.calls.append(f"run: {' '.join(cmd)}")
        cmd_key = cmd[0]
        if cmd_key == "python3" and "-m" in cmd:
            idx = cmd.index("-m")
            if len(cmd) > idx + 1:
                cmd_key = cmd[idx + 1]
        raw_result = self.return_codes.get(cmd_key, 0)
        result: int = raw_result if isinstance(raw_result, int) else 0
        return result

    def run_oc(
        self,
        agent: str,
        prompt: str,
        pipeline_name: str | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int:
        """Simulate OpenCode agent execution."""
        self.calls.append(f"run_oc: {agent}")
        raw_result = self.return_codes.get(f"oc:{agent}", 0)
        result: int = raw_result if isinstance(raw_result, int) else 0
        return result

    def run_ddev(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> tuple[int, str]:
        """Execute ddev command and return exit code + output."""
        self.calls.append(f"run_ddev: {' '.join(cmd)}")
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            log_file.touch()
        ec_val = self.return_codes.get("ddev", 0)
        ec = ec_val if isinstance(ec_val, int) else 0
        stdout_val = self.return_codes.get("ddev:stdout", "")
        stdout = stdout_val if isinstance(stdout_val, str) else ""
        return ec, stdout

    def run_captured(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> tuple[int, str]:
        """Execute command and capture output."""
        self.calls.append(f"run_captured: {' '.join(cmd)}")
        cmd_key = cmd[0]
        if cmd_key == "python3" and "-m" in cmd:
            idx = cmd.index("-m")
            if len(cmd) > idx + 1:
                cmd_key = cmd[idx + 1]

        stdout_val = self.return_codes.get(f"{cmd_key}:stdout", "")
        stdout = stdout_val if isinstance(stdout_val, str) else ""
        ec_val = self.return_codes.get(cmd_key, 0)
        ec = ec_val if isinstance(ec_val, int) else 0
        return ec, stdout


class MockGatingManager:
    """Mock GatingManagerProtocol for testing."""

    __slots__ = ("completed_steps", "should_run_calls")

    def __init__(self) -> None:
        self.should_run_calls: list[tuple[str | int, ...]] = []
        self.completed_steps: set[str | int] = set()

    def should_run(self, step_identifier: str | int) -> bool:
        """Track calls and return deterministic result."""
        self.should_run_calls.append((step_identifier,))
        return True

    def mark_completed(self, step_identifier: str | int) -> None:
        """Mark a step as completed."""
        self.completed_steps.add(step_identifier)


class MockPipelineContext(PipelineContext[T]):
    """Mock PipelineContext extending the real base class for type compatibility.

    This class extends PipelineContext directly to maintain full type compatibility
    with production code while providing test-specific behavior through constructor
    parameter defaults. It properly handles __slots__ by using object.__setattr__.

    Usage:
        >>> ctx = MockPipelineContext[object](
        ...     runner=MockCommandRunner(),
        ...     metadata=MetadataFixture()
        ... )
        >>> assert isinstance(ctx.runner, MockCommandRunner)
    """

    def __init__(
        self,
        runner: CommandRunnerProtocol | None = None,
        plan: Path | None = None,
        run_dir: Path | None = None,
        metadata: T | None = None,
        start_at: str | int | None = None,
        force: bool = False,
        gating: GatingManagerProtocol | None = None,
        total_loops: int = 0,
        dynamic_fields: dict[str, str] | None = None,
        data_root: Path | None = None,
        ignored_paths: list[str] | None = None,
    ) -> None:
        """Initialize mock context with proper type annotations.

        Args:
            runner: CommandRunnerProtocol instance (defaults to MockCommandRunner)
            plan: Path to markdown plan file
            run_dir: Runtime artifact directory
            metadata: Domain-specific data container
            start_at: Optional resume point
            force: Bypass gating flag
            gating: GatingManagerProtocol instance
            total_loops: Iteration counter
            dynamic_fields: Arbitrary loop counters dict
            data_root: Base directory override
            ignored_paths: Paths to exclude from processing
        """
        _runner = runner if runner is not None else MockCommandRunner()
        _plan = plan if plan is not None else Path("/fake/plan.md")
        _run_dir = run_dir if run_dir is not None else Path("/fake/run")
        _dynamic_fields = dynamic_fields if dynamic_fields is not None else {}
        _ignored_paths = ignored_paths if ignored_paths is not None else []

        # Use object.__setattr__ to bypass __slots__ validation during init
        object.__setattr__(self, "runner", _runner)
        object.__setattr__(self, "plan", _plan)
        object.__setattr__(self, "run_dir", _run_dir)
        object.__setattr__(self, "start_at", start_at)
        object.__setattr__(self, "force", force)
        object.__setattr__(self, "gating", gating)
        object.__setattr__(self, "total_loops", total_loops)
        object.__setattr__(self, "dynamic_fields", _dynamic_fields)
        object.__setattr__(self, "data_root", data_root)
        object.__setattr__(self, "ignored_paths", _ignored_paths)
        object.__setattr__(self, "metadata", metadata)


def create_test_context(
    tmp_path: Path,
    start_at: str | int | None = None,
    gating: GatingManagerProtocol | None = None,
) -> MockPipelineContext[object]:
    """Helper to create PipelineContext with proper gating injection.

    Args:
        tmp_path: Temporary directory path from pytest fixture
        start_at: Optional resume point (slug or index)
        gating: Optional explicit gating manager override

    Returns:
        MockPipelineContext instance with all dependencies properly injected
    """
    runner = MockCommandRunner()

    if gating is None:
        from opencode_pipelines.core.gating import create_gating_manager_from_context

        gating = create_gating_manager_from_context(start_at)

    metadata = MetadataFixture()

    return MockPipelineContext[object](
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        gating=gating,
        start_at=start_at,
        metadata=metadata,
    )


@pytest.fixture
def fake_runner() -> MockCommandRunner:
    """Provide MockCommandRunner instance for all tests."""
    return MockCommandRunner()


@pytest.fixture
def mock_gating_manager() -> MockGatingManager:
    """Provide MockGatingManager for tests needing gating control."""
    return MockGatingManager()


@pytest.fixture
def pipeline_context(
    tmp_path: Path, fake_runner: MockCommandRunner
) -> MockPipelineContext[object]:
    """Create a fully-typed PipelineContext for testing.

    Args:
        tmp_path: pytest temporary directory fixture
        fake_runner: Mock command runner from conftest

    Returns:
        MockPipelineContext with all dependencies explicitly injected
    """
    return create_test_context(tmp_path)


@pytest.fixture
def pipeline_context_with_start_at(
    tmp_path: Path, fake_runner: MockCommandRunner
) -> MockPipelineContext[object]:
    """Create PipelineContext with start_at and explicitly injected gating.

    Args:
        tmp_path: pytest temporary directory fixture
        fake_runner: Mock command runner from conftest

    Returns:
        MockPipelineContext with start_at='implement' and corresponding gating manager
    """
    return create_test_context(tmp_path, start_at="implement")


@pytest.fixture
def mock_command_runner() -> MockCommandRunner:
    """Provide a plain MockCommandRunner for tests."""
    return MockCommandRunner()


# Backward compatibility aliases
FakeRunner = MockCommandRunner


# ============================================================================
# Ephemeral Testing Fixtures - Shared Across All Test Modules
# ============================================================================


@pytest.fixture
def isolated_temp_dir() -> Generator[Path, None, None]:
    """Create a completely isolated temporary directory for testing.

    Each test gets its own unique temp directory that is automatically cleaned up.
    This prevents test isolation issues from shared /tmp state.

    Usage:
        def test_something(isolated_temp_dir: Path):
            work_dir = isolated_temp_dir / "work"
            work_dir.mkdir()
            # tests use work_dir here

    This fixture is designed to be used by all test modules (core, qa, blueprint_implementer)
    to ensure proper isolation and prevent pollution of global /tmp state.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def backup_manager_fixture(
    isolated_temp_dir: Path,
) -> Generator[BackupManager, None, None]:
    """Create a BackupManager instance with isolated temp directory.

    This fixture ensures each test gets a fresh BackupManager with its own
    isolated backup directory, preventing state pollution between tests.

    Usage:
        def test_backup(backup_manager_fixture: BackupManager):
            # Use backup_manager_fixture directly
            pass

    Or customize the backup directory location:
        def test_backup(isolated_temp_dir: Path):
            manager = BackupManager(backup_dir=isolated_temp_dir / "backups")
            # use manager

    This fixture is designed to be used by all test modules that need to test
    file backup/restore functionality.
    """
    manager = BackupManager(backup_dir=isolated_temp_dir / "backups")
    yield manager


@pytest.fixture(autouse=True)
def cleanup_tmp_after_test(
    isolated_temp_dir: Path,
) -> Generator[None, None, None]:
    """Ensure no test leaves files in /tmp that could pollute other tests.

    This is an autouse fixture that runs for every test, ensuring isolation.
    It cleans up any stray "standards_enforcer_backups" directory that might
    have been left by a misconfigured test using the default backup location.
    """
    yield  # Test runs here

    # After each test, ensure no stray files were left in global temp locations
    standards_backup = Path(tempfile.gettempdir()) / "standards_enforcer_backups"
    if standards_backup.exists():
        with suppress(OSError):
            shutil.rmtree(standards_backup)


@pytest.fixture
def temp_file(isolated_temp_dir: Path) -> Generator[Path, None, None]:
    """Create a temporary file within an isolated directory.

    Usage:
        def test_read(temp_file: Path):
            content = temp_file.read_text()

    This fixture provides a pre-created empty file in an isolated temp directory,
    useful for testing read/write operations without needing to create the parent dir.
    """
    temp_file_path = isolated_temp_dir / "temp_file.txt"
    temp_file_path.write_text("")  # Create empty file
    yield temp_file_path


@pytest.fixture
def temp_directory(isolated_temp_dir: Path) -> Generator[Path, None, None]:
    """Alias for isolated_temp_dir - provides clearer naming when you need a directory.

    Usage:
        def test_with_dir(temp_directory: Path):
            # Use as base directory for test files/subdirs
            pass
    """
    yield isolated_temp_dir


@pytest.fixture
def nonexistent_path(tmp_path: Path) -> Generator[Path, None, None]:
    """Create a guaranteed non-existent path within tmp_path.

    This fixture explicitly removes any subdirectory with this name before yield,
    ensuring the path doesn't exist even if created by previous tests.
    Uses UUID-based unique names to prevent collisions between tests.

    Usage:
        def test_nonexistent_dir(nonexistent_path: Path):
            # nonexistent_path is guaranteed not to exist
            assert not nonexistent_path.exists()
            # Use it in your test
            pass

    This fixture is designed to be used by all test modules (core, qa, blueprint_implementer)
    to ensure proper isolation when testing non-existent directory scenarios.
    """
    import uuid

    nonexistent = tmp_path / f"nonexistent_{uuid.uuid4().hex[:16]}"

    # Explicitly remove if it exists (from other tests running in same tmp_path)
    try:
        if nonexistent.exists() or nonexistent.is_symlink():
            nonexistent.unlink(missing_ok=True)
    except OSError:
        pass

    yield nonexistent

    # Cleanup after test - ensure path is removed
    try:
        if nonexistent.exists():
            nonexistent.unlink(missing_ok=True)
    except OSError:
        pass


@pytest.fixture
def sample_checkpoint(tmp_path: Path) -> StateCheckpoint:
    """Provide a sample StateCheckpoint instance for testing.

    This fixture creates a minimal checkpoint with standard test values
    that can be used across multiple checkpoint-related tests.

    Returns:
        StateCheckpoint instance with sample data
    """
    return StateCheckpoint(
        php_file=str(tmp_path / "test.php"),
        rel_path="test.php",
        rel_noext="test",
        run_dir=str(tmp_path),
        total_loops=5,
        dynamic_fields={"loop_a": 3},
        test_exit_code=0,
    )


# ============================================================================
# Test Isolation: Clean up __orig_bases__ pollution
# ============================================================================


@pytest.fixture(autouse=True)
def cleanup_orig_bases() -> Generator[None, None, None]:
    """Clean up __orig_bases__ modifications after each test.

    Some tests manipulate __orig_bases__ on FnStep and PipelineContext classes
    to simulate different type parameters for testing runtime type extraction.
    This autouse fixture ensures these modifications don't leak between tests.

    Usage:
        This fixture runs automatically for all tests - no explicit usage needed.

    See: test_execution_validation.py for tests that require __orig_bases__ manipulation.
    """
    # Save original __orig_bases__ if they exist
    fnstep_orig = getattr(FnStep, "__orig_bases__", None)
    ctx_orig = getattr(PipelineContext, "__orig_bases__", None)

    yield  # Test runs here

    # Restore original __orig_bases__ after test
    if fnstep_orig is not None:
        FnStep.__orig_bases__ = fnstep_orig  # type: ignore[attr-defined]
    else:
        with suppress(AttributeError):
            delattr(FnStep, "__orig_bases__")

    if ctx_orig is not None:
        PipelineContext.__orig_bases__ = ctx_orig  # type: ignore[attr-defined]
    else:
        with suppress(AttributeError):
            delattr(PipelineContext, "__orig_bases__")
