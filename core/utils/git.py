# Git Helper Utilities

"""Utility layer: Git repository operations and diff validation."""

from __future__ import annotations

from pathlib import Path
import re
import shutil
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol
    from opencode_pipelines.core.interfaces.metadata import MetadataProtocol
    from opencode_pipelines.core.models import PipelineContext


def in_git_repo(
    runner: CommandRunnerProtocol,
) -> bool:
    """Return True if the project root is inside a git repository.

    Checks for git binary availability and runs git rev-parse to verify
    we're within a working tree. Returns False if git is not installed
    or if the current directory is not part of a git repo.

    Args:
        runner: CommandRunner instance for executing shell commands

    Returns:
        True if inside a git repository, False otherwise
    """
    if not shutil.which("git"):
        return False
    result: int = runner.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
    )
    return result == 0


def _module_root_from_rel(rel_path: str) -> str:
    """Extract web/modules/custom/<module> from a relative path.

    Parses the Drupal module path structure to extract the module root directory.
    Falls back to parent directory if pattern doesn't match.

    Args:
        rel_path: Relative path from project root (e.g., "web/modules/custom/dywm/src/Class.php")

    Returns:
        Module root path string (e.g., "web/modules/custom/dywm")
    """
    m = re.match(r"(web/modules/custom/[^/]+)/.*", rel_path)
    if m:
        return m.group(1)
    return str(Path(rel_path).parent)


def _git_changed_files(
    scope: str, runner: CommandRunnerProtocol
) -> list[str]:
    """List modified and untracked files in git scope.

    Args:
        scope: Directory path to check for changes (module root)
        runner: CommandRunner instance for executing shell commands

    Returns:
        List of changed file paths relative to repository root
    """
    _exit_code, stdout = runner.run_captured(
        ["git", "ls-files", "--modified", "--others", "--exclude-standard", scope]
    )
    return [f for f in stdout.splitlines() if f]


def enforce_tests_only_diff(ctx: PipelineContext[object]) -> bool:
    """Fail if non-test files were modified within the module root.

    This is a security gate that ensures only test files have been modified
    during validation phases, preventing accidental or unauthorized code changes.

    Allowed modifications:
      - Files in .opencode/ directory
      - .gitignore, composer.json, composer.lock
      - Files containing /tests/ or ending with Test.php

    Ignored paths from ctx.ignored_paths are also allowed.

    Args:
        ctx: PipelineContext containing runner and module path information

    Returns:
        True if only test files modified (or no changes), False if non-test edits detected
    """
    if not in_git_repo(ctx.runner):
        print("i️  Not a git repo (or git missing) — skipping diff gate.")
        return True

    metadata = cast("MetadataProtocol", ctx.metadata)
    module_root = _module_root_from_rel(getattr(metadata, "rel_path", "") or "")
    changed = _git_changed_files(module_root, ctx.runner)

    if not changed:
        print(f"i️  No unpermitted file changes detected in module root: {module_root}")
        return True

    bad = []
    for f in changed:
        # Ignore paths specifically ignored by this pipeline context
        is_ignored = False
        for ignored_path in ctx.ignored_paths:
            if f.startswith(ignored_path):
                is_ignored = True
                break
        if is_ignored:
            continue

        if f.startswith(".opencode/"):
            continue
        if f in (".gitignore", "composer.json", "composer.lock"):
            continue
        if "/tests/" in f or "/Tests/" in f or f.endswith("Test.php"):
            continue
        bad.append(f)

    if bad:
        print(f"⛔  Diff gate failed: non-test files were modified in {module_root}:")
        for file_path in bad:
            print(f"  - {file_path}")

        from opencode_pipelines.core.plan import PlanFile

        log_msg = ", ".join(bad)
        PlanFile(ctx.plan).append_activity(
            f"Orchestrator: Diff Gate failed (non-test files modified: {log_msg})"
        )
        return False

    return True
