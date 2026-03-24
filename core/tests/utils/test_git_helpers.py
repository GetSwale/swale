# Test file for git helper utilities

"""Unit tests for git utility functions: in_git_repo, enforce_tests_only_diff."""

from collections.abc import Generator
from pathlib import Path
import shutil
import tempfile
from unittest.mock import MagicMock, patch

import pytest

from opencode_pipelines.core.runner import CommandRunner


@pytest.fixture
def tmp_dir() -> Generator[Path, None, None]:
    """Create temporary directory for test files."""
    tmp = Path(tempfile.mkdtemp())
    yield tmp
    shutil.rmtree(tmp)


class TestInGitRepo:
    """Tests for in_git_repo() function."""

    def test_in_git_repo_true(self, tmp_dir: Path) -> None:
        """Test detection when inside git repository."""
        runner = MagicMock(spec=CommandRunner)
        runner.run.return_value = 0

        from opencode_pipelines.core.utils.git import in_git_repo

        result = in_git_repo(runner)

        assert result is True
        runner.run.assert_called_once_with(
            ["git", "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
        )

    def test_in_git_repo_false(self, tmp_dir: Path) -> None:
        """Test detection when not inside git repository."""
        runner = MagicMock(spec=CommandRunner)
        runner.run.return_value = 1

        from opencode_pipelines.core.utils.git import in_git_repo

        result = in_git_repo(runner)

        assert result is False


class TestEnforceTestsOnlyDiff:
    """Tests for enforce_tests_only_diff() function."""

    def test_enforce_tests_only_diff_no_git(self, tmp_dir: Path) -> None:
        """Test that enforcement passes when git is not available."""

        runner = MagicMock(spec=CommandRunner)

        ctx = MagicMock()
        ctx.runner = runner
        # Use metadata container for domain fields (new pattern)
        ctx.metadata = MagicMock()
        ctx.metadata.php_file = tmp_dir / "Foo.php"
        ctx.metadata.rel_path = (
            "web/modules/custom/foo/src/Controller/FooController.php"
        )
        ctx.data_root = tmp_dir

        with patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=False):
            from opencode_pipelines.core.utils.git import enforce_tests_only_diff

            result = enforce_tests_only_diff(ctx)

            assert result is True

    def test_enforce_tests_only_diff_empty_diff(self, tmp_dir: Path) -> None:
        """Test enforcement passes when diff is empty."""
        runner = MagicMock(spec=CommandRunner)

        ctx = MagicMock()
        ctx.runner = runner
        # Use metadata container for domain fields (new pattern)
        ctx.metadata = MagicMock()
        ctx.metadata.php_file = tmp_dir / "Foo.php"
        ctx.metadata.rel_path = (
            "web/modules/custom/foo/src/Controller/FooController.php"
        )
        ctx.data_root = tmp_dir

        with (
            patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
            patch(
                "opencode_pipelines.core.utils.git._git_changed_files", return_value=[]
            ),
        ):
            from opencode_pipelines.core.utils.git import enforce_tests_only_diff

            result = enforce_tests_only_diff(ctx)

            assert result is True

    def test_enforce_tests_only_diff_test_files_only(self, tmp_dir: Path) -> None:
        """Test enforcement passes when only test files were modified."""
        runner = MagicMock(spec=CommandRunner)

        ctx = MagicMock()
        ctx.runner = runner
        # Use metadata container for domain fields (new pattern)
        ctx.metadata = MagicMock()
        ctx.metadata.php_file = tmp_dir / "Foo.php"
        ctx.metadata.rel_path = "web/modules/custom/foo/tests/src/Unit/FooTest.php"
        ctx.data_root = tmp_dir

        # Simulate test file changes only
        test_files = [
            "tests/src/Unit/FooTest.php",
            "web/modules/custom/foo/tests/src/Kernel/FooTest.php",
        ]

        with (
            patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
            patch(
                "opencode_pipelines.core.utils.git._git_changed_files",
                return_value=test_files,
            ),
        ):
            from opencode_pipelines.core.utils.git import enforce_tests_only_diff

            result = enforce_tests_only_diff(ctx)

            assert result is True

    def test_enforce_tests_only_diff_non_test_changes(self, tmp_dir: Path) -> None:
        """Test enforcement fails when non-test files were modified."""
        runner = MagicMock(spec=CommandRunner)

        ctx = MagicMock()
        ctx.runner = runner
        # Use metadata container for domain fields (new pattern)
        ctx.metadata = MagicMock()
        ctx.metadata.php_file = tmp_dir / "Foo.php"
        ctx.metadata.rel_path = (
            "web/modules/custom/foo/src/Controller/FooController.php"
        )
        ctx.data_root = tmp_dir

        # Simulate non-test file changes
        non_test_files = [
            "src/Controller/FooController.php",
            "modules/custom/foo/src/Service/FooService.php",
        ]

        with (
            patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
            patch(
                "opencode_pipelines.core.utils.git._git_changed_files",
                return_value=non_test_files,
            ),
        ):
            from opencode_pipelines.core.utils.git import enforce_tests_only_diff

            result = enforce_tests_only_diff(ctx)

            assert result is False

    def test_enforce_tests_only_diff_mixed_changes(self, tmp_dir: Path) -> None:
        """Test enforcement fails when both test and non-test files were modified."""
        runner = MagicMock(spec=CommandRunner)

        ctx = MagicMock()
        ctx.runner = runner
        # Use metadata container for domain fields (new pattern)
        ctx.metadata = MagicMock()
        ctx.metadata.php_file = tmp_dir / "Foo.php"
        ctx.metadata.rel_path = "web/modules/custom/foo/tests/src/Unit/FooTest.php"
        ctx.data_root = tmp_dir

        # Simulate mixed changes
        mixed_files = [
            "tests/src/Unit/FooTest.php",
            "src/Controller/FooController.php",  # Non-test file
        ]

        with (
            patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
            patch(
                "opencode_pipelines.core.utils.git._git_changed_files",
                return_value=mixed_files,
            ),
        ):
            from opencode_pipelines.core.utils.git import enforce_tests_only_diff

            result = enforce_tests_only_diff(ctx)

            assert result is False

    def test_enforce_tests_only_diff_kernel_test(self, tmp_dir: Path) -> None:
        """Test that Kernel tests are also allowed."""
        runner = MagicMock(spec=CommandRunner)

        ctx = MagicMock()
        ctx.runner = runner
        # Use metadata container for domain fields (new pattern)
        ctx.metadata = MagicMock()
        ctx.metadata.php_file = tmp_dir / "Foo.php"
        ctx.metadata.rel_path = "web/modules/custom/foo/tests/src/Kernel/FooTest.php"
        ctx.data_root = tmp_dir

        kernel_test_files = [
            "web/modules/custom/foo/tests/src/Kernel/FooTest.php",
            "tests/Functional/FooFunctionalTest.php",
        ]

        with (
            patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
            patch(
                "opencode_pipelines.core.utils.git._git_changed_files",
                return_value=kernel_test_files,
            ),
        ):
            from opencode_pipelines.core.utils.git import enforce_tests_only_diff

            result = enforce_tests_only_diff(ctx)

            assert result is True
