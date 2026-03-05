# Utils package exports

"""Public API for utility functions in the opencode_pipelines.core package."""

from opencode_pipelines.core.utils.git import (
    _git_changed_files,
    _module_root_from_rel,
    enforce_tests_only_diff,
    in_git_repo,
)

# Private functions (_module_root_from_rel, _git_changed_files) not exported
__all__ = [
    "_git_changed_files",
    "_module_root_from_rel",
    "enforce_tests_only_diff",
    "in_git_repo",
]
