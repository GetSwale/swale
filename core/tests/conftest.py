from pathlib import Path
from typing import Any

# Add the source directory to Python path at pytest startup
# This is more robust than individual test files doing sys.path.insert()
PIPELINES_ROOT = Path(__file__).parent.parent


class FakeRunner:
    """
    Mimics CommandRunner but logs calls and returns pre-defined values.
    """
    def __init__(self, project_root: Path | None = None, oc_run_path: Path | None = None):
        self.calls = []
        self.return_codes = {}  # cmd_key -> exit_code
        self.project_root = project_root or Path("/fake/project/root")
        self.oc_run_path = oc_run_path or self.project_root / ".opencode/bin/oc-run.sh"

    def register_capture(self, cmd: list[str], stdout: str = "", exit_code: int = 0):
        """Helper to register return values for run_captured."""
        cmd_key = cmd[0]
        if cmd_key == "python3" and "-m" in cmd:
            idx = cmd.index("-m")
            if len(cmd) > idx + 1:
                cmd_key = cmd[idx + 1]
        self.return_codes[cmd_key] = exit_code
        self.return_codes[f"{cmd_key}:stdout"] = stdout

    def register_ddev_exit(self, cmd: list[str], exit_code: int):
        """Helper to register return values for run_ddev."""
        # Simple implementation for now
        self.return_codes["ddev"] = exit_code

    def run(self, cmd: list[str], **kwargs: Any) -> int:
        self.calls.append(("run", cmd, kwargs))
        # Default to 0, or check specific command
        cmd_key = cmd[0]
        # For python -m commands, use the module name as key
        if cmd_key == "python3" and "-m" in cmd:
            idx = cmd.index("-m")
            if len(cmd) > idx + 1:
                cmd_key = cmd[idx + 1]

        return self.return_codes.get(cmd_key, 0)

    def run_oc(self, agent: str, prompt: str) -> int:
        self.calls.append(("run_oc", agent, prompt))
        return self.return_codes.get(f"oc:{agent}", 0)

    def run_ddev(self, cmd: list[str], log_file: Path | None = None) -> tuple[int, str]:
        self.calls.append(("run_ddev", cmd, log_file))
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            log_file.touch()
        ec = self.return_codes.get("ddev", 0)
        stdout = self.return_codes.get("ddev:stdout", "")
        return ec, stdout

    def run_captured(self, cmd: list[str], log_file: Path | None = None, **kwargs: Any) -> tuple[int, str]:
        self.calls.append(("run_captured", cmd, log_file, kwargs))
        cmd_key = cmd[0]
        # For python -m commands, use the module name as key
        if cmd_key == "python3" and "-m" in cmd:
            idx = cmd.index("-m")
            if len(cmd) > idx + 1:
                cmd_key = cmd[idx + 1]

        stdout = self.return_codes.get(f"{cmd_key}:stdout", "")
        ec = self.return_codes.get(cmd_key, 0)
        return ec, stdout


def create_test_context(
    tmp_path: Path,
    start_at: str | int | None = None,
    gating=None  # Allow override for testing
) -> "PipelineContext":
    """Helper to create PipelineContext with proper gating injection."""
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.qa.models import QAMetadata

    runner = FakeRunner()

    if gating is None:
        from opencode_pipelines.core.gating import create_gating_manager_from_context
        gating = create_gating_manager_from_context(start_at)

    metadata = QAMetadata(
        php_file=tmp_path / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
    )

    return PipelineContext[QAMetadata](
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        gating=gating,  # Explicit injection
        start_at=start_at,
        metadata=metadata,
    )
