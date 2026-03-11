"""Test fixtures for QA pipeline - inherits from core/tests/conftest.py."""

# Pytest automatically discovers fixtures from parent directory conftest.py files.
# All fixtures defined in ../core/tests/conftest.py are available here, including:
#   - isolated_temp_dir: Isolated temp directory for each test
#   - backup_manager_fixture: BackupManager with isolated backup dir
#   - cleanup_tmp_after_test: Auto-cleanup of global /tmp state
#   - temp_file: Pre-created empty temp file
#   - temp_directory: Alias for isolated_temp_dir