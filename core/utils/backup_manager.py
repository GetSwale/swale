"""File backup utilities with SHA256 checksum verification."""

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import shutil
import tempfile


@dataclass(frozen=False)
class BackupManifestEntry:
    """Single entry in the backup manifest."""

    file_path: str
    checksum: str
    original_size: int


@dataclass(frozen=False)
class BackupManager:
    """Manages file backups with SHA256 checksum verification for rollback capability."""

    backup_dir: Path = field(
        default_factory=lambda: (
            Path(tempfile.gettempdir()) / "standards_enforcer_backups"
        )
    )
    manifest_path: Path = field(init=False)
    _manifest: list[BackupManifestEntry] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        """Initialize backup directory and manifest path."""
        # Ensure parent directory exists - use exist_ok=True for race safety
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.backup_dir / "backup_manifest.json"
        self._load_manifest()

    def _load_manifest(self) -> None:
        """Load existing manifest from disk if present."""
        try:
            # Atomic read to prevent TOCTOU race conditions in concurrent test runs
            data = json.loads(self.manifest_path.read_text())
            self._manifest = [
                BackupManifestEntry(
                    file_path=entry["file_path"],
                    checksum=entry["checksum"],
                    original_size=entry["original_size"],
                )
                for entry in data
            ]
        except FileNotFoundError:
            # Expected if first time or concurrent delete
            self._manifest = []
        except (json.JSONDecodeError, KeyError):
            # Corrupt manifest
            self._manifest = []

    def _save_manifest(self) -> None:
        """Save manifest to disk."""
        data = [
            {
                "file_path": entry.file_path,
                "checksum": entry.checksum,
                "original_size": entry.original_size,
            }
            for entry in self._manifest
        ]
        # Ensure parent directory exists before writing
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        self.manifest_path.write_text(json.dumps(data, indent=2))

    def backup_file(self, file_path: Path) -> BackupManifestEntry:
        """Create verified backup of a file.

        Args:
            file_path: Path to the file to backup.

        Returns:
            BackupManifestEntry with checksum and metadata.

        Raises:
            FileNotFoundError: If file_path does not exist.
        """
        content = file_path.read_bytes()
        checksum = hashlib.sha256(content).hexdigest()

        try:
            relative_path = str(file_path.relative_to(Path.cwd()))
        except ValueError:
            relative_path = str(file_path.absolute())

        safe_filename = hashlib.sha256(relative_path.encode()).hexdigest()[:16]
        backup_path = self.backup_dir / f"{safe_filename}.backup"

        backup_path.write_bytes(content)

        entry = BackupManifestEntry(
            file_path=relative_path,
            checksum=checksum,
            original_size=len(content),
        )
        self._manifest.append(entry)
        self._save_manifest()
        return entry

    def restore_file(self, file_path: Path) -> bool:
        """Restore a backed-up file with checksum verification.

        Args:
            file_path: Path to the file to restore.

        Returns:
            True if restoration successful, False otherwise.
        """
        try:
            path_to_match = str(file_path.relative_to(Path.cwd()))
        except ValueError:
            path_to_match = str(file_path.absolute())

        manifest_entry = next(
            (e for e in self._manifest if e.file_path == path_to_match),
            None,
        )

        if not manifest_entry:
            return False

        safe_filename = hashlib.sha256(manifest_entry.file_path.encode()).hexdigest()[
            :16
        ]
        backup_path = self.backup_dir / f"{safe_filename}.backup"

        # Use EAFY pattern (try-except) instead of LBYL (if exists) to prevent TOCTOU race conditions
        try:
            restored_content = backup_path.read_bytes()
        except FileNotFoundError:
            return False

        current_checksum = hashlib.sha256(restored_content).hexdigest()

        if current_checksum != manifest_entry.checksum:
            return False

        file_path.write_bytes(restored_content)
        return True

    def rollback_all(self) -> int:
        """Restore all backed-up files; returns count of successes.

        Returns:
            Number of successful restorations.
        """
        success_count = 0
        for entry in self._manifest:
            file_path = Path(entry.file_path)
            if self.restore_file(file_path):
                success_count += 1
        return success_count

    def cleanup(self) -> None:
        """Remove backup directory after successful run."""
        if self.backup_dir.exists():
            shutil.rmtree(self.backup_dir)
