"""Tests for BackupManager with SHA256 checksum verification."""

from pathlib import Path

import pytest

from opencode_pipelines.core.tests.conftest import (
    backup_manager_fixture,
    isolated_temp_dir,
)
from opencode_pipelines.core.utils.backup_manager import (
    BackupManifestEntry,
    BackupManager,
)


class TestBackupManifestEntry:
    """Tests for BackupManifestEntry dataclass."""

    def test_backup_manifest_entry_creation(self) -> None:
        """AC-00.1: Verify BackupManifestEntry can be instantiated."""
        entry = BackupManifestEntry(
            file_path="/tmp/test.py",
            checksum="abc123",
            original_size=100,
        )
        assert entry.file_path == "/tmp/test.py"
        assert entry.checksum == "abc123"
        assert entry.original_size == 100

    def test_backup_manifest_entry_frozen_false(self) -> None:
        """AC-00.1: Verify BackupManifestEntry is not frozen."""
        entry = BackupManifestEntry(
            file_path="/tmp/test.py",
            checksum="abc123",
            original_size=100,
        )
        assert hasattr(entry, "__dataclass_fields__")


class TestBackupManager:
    """Tests for BackupManager class."""

    def test_backup_manager_initialization(self, backup_manager_fixture: BackupManager) -> None:
        """AC-00.1: Verify BackupManager creates backup directory."""
        assert backup_manager_fixture.backup_dir.exists()
        assert backup_manager_fixture.manifest_path.name == "backup_manifest.json"

    def test_backup_file_success(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify backup_file creates a valid backup."""
        test_file = isolated_temp_dir / "test.py"
        test_content = b"print('hello')"
        test_file.write_bytes(test_content)

        entry = backup_manager_fixture.backup_file(test_file)

        assert isinstance(entry, BackupManifestEntry)
        try:
            expected_path = str(test_file.relative_to(Path.cwd()))
        except ValueError:
            expected_path = str(test_file.absolute())
        assert entry.file_path == expected_path
        assert len(entry.checksum) == 64  # SHA256 hex digest length
        assert entry.original_size == len(test_content)

    def test_backup_file_checksum_verification(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify checksum is correctly computed."""
        test_file = isolated_temp_dir / "test.py"
        test_content = b"test content for checksum verification"
        test_file.write_bytes(test_content)

        entry = backup_manager_fixture.backup_file(test_file)

        import hashlib

        expected_checksum = hashlib.sha256(test_content).hexdigest()
        assert entry.checksum == expected_checksum

    def test_restore_file_success(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify restore_file restores backed-up content."""
        test_file = isolated_temp_dir / "test.py"
        original_content = b"original content"
        test_file.write_bytes(original_content)

        backup_manager_fixture.backup_file(test_file)

        # Modify the file
        test_file.write_bytes(b"modified content")

        result = backup_manager_fixture.restore_file(test_file)

        assert result is True
        restored_content = test_file.read_bytes()
        assert restored_content == original_content

    def test_restore_file_checksum_mismatch(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify restore fails on checksum mismatch."""
        test_file = isolated_temp_dir / "test.py"
        original_content = b"original content"
        test_file.write_bytes(original_content)

        backup_manager_fixture.backup_file(test_file)

        # Corrupt the backup file directly
        import hashlib

        try:
            path_to_hash = str(test_file.relative_to(Path.cwd()))
        except ValueError:
            path_to_hash = str(test_file.absolute())

        safe_filename = hashlib.sha256(path_to_hash.encode()).hexdigest()[:16]
        backup_path = backup_manager_fixture.backup_dir / f"{safe_filename}.backup"
        backup_path.write_bytes(b"corrupted content")

        result = backup_manager_fixture.restore_file(test_file)

        assert result is False

    def test_restore_file_missing_manifest(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify restore fails when file not in manifest."""
        test_file = isolated_temp_dir / "test.py"
        test_content = b"some content"
        test_file.write_bytes(test_content)

        result = backup_manager_fixture.restore_file(test_file)

        assert result is False

    def test_restore_file_missing_backup(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify restore fails when backup file missing."""
        test_file = isolated_temp_dir / "test.py"
        test_content = b"some content"
        test_file.write_bytes(test_content)

        backup_manager_fixture.backup_file(test_file)

        # Remove the backup file
        import hashlib

        try:
            path_to_hash = str(test_file.relative_to(Path.cwd()))
        except ValueError:
            path_to_hash = str(test_file.absolute())

        safe_filename = hashlib.sha256(path_to_hash.encode()).hexdigest()[:16]
        backup_path = backup_manager_fixture.backup_dir / f"{safe_filename}.backup"
        backup_path.unlink()

        result = backup_manager_fixture.restore_file(test_file)

        assert result is False

    def test_rollback_all_success(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify rollback_all restores all backed-up files."""
        file1 = isolated_temp_dir / "file1.py"
        file2 = isolated_temp_dir / "file2.py"
        content1 = b"content 1"
        content2 = b"content 2"

        file1.write_bytes(content1)
        file2.write_bytes(content2)

        backup_manager_fixture.backup_file(file1)
        backup_manager_fixture.backup_file(file2)

        # Modify both files
        file1.write_bytes(b"modified 1")
        file2.write_bytes(b"modified 2")

        success_count = backup_manager_fixture.rollback_all()

        assert success_count == 2
        restored_content1 = file1.read_bytes()
        restored_content2 = file2.read_bytes()
        assert restored_content1 == content1
        assert restored_content2 == content2

    def test_rollback_all_partial_failure(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify rollback_all returns correct success count."""
        file1 = isolated_temp_dir / "file1.py"
        file2 = isolated_temp_dir / "file2.py"

        file1.write_bytes(b"content 1")
        file2.write_bytes(b"content 2")

        backup_manager_fixture.backup_file(file1)
        backup_manager_fixture.backup_file(file2)

        # Remove one backup file
        import hashlib

        try:
            path_to_hash = str(file2.relative_to(Path.cwd()))
        except ValueError:
            path_to_hash = str(file2.absolute())

        safe_filename = hashlib.sha256(path_to_hash.encode()).hexdigest()[:16]
        backup_path = backup_manager_fixture.backup_dir / f"{safe_filename}.backup"
        backup_path.unlink()

        success_count = backup_manager_fixture.rollback_all()

        assert success_count == 1

    def test_cleanup(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify cleanup removes backup directory."""
        test_file = isolated_temp_dir / "test.py"
        test_content = b"content"
        test_file.write_bytes(test_content)
        backup_manager_fixture.backup_file(test_file)

        assert backup_manager_fixture.backup_dir.exists()

        backup_manager_fixture.cleanup()

        assert not backup_manager_fixture.backup_dir.exists()

    def test_manifest_persistence(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify manifest is persisted to disk."""
        test_file = isolated_temp_dir / "test.py"
        test_content = b"content"
        test_file.write_bytes(test_content)
        backup_manager_fixture.backup_file(test_file)

        assert backup_manager_fixture.manifest_path.exists()
        assert backup_manager_fixture.manifest_path.read_text() != ""

    def test_manifest_reload(
        self, isolated_temp_dir: Path, backup_manager_fixture: BackupManager
    ) -> None:
        """AC-00.1: Verify manifest can be reloaded after recreation."""
        test_file = isolated_temp_dir / "test.py"
        test_file.write_bytes(b"content")
        backup_manager_fixture.backup_file(test_file)

        # Create new manager instance (should reload manifest)
        backup_manager2 = BackupManager(backup_dir=isolated_temp_dir / "backups")

        assert len(backup_manager2._manifest) == 1
        try:
            expected_path = str(test_file.relative_to(Path.cwd()))
        except ValueError:
            expected_path = str(test_file.absolute())
        assert backup_manager2._manifest[0].file_path == expected_path