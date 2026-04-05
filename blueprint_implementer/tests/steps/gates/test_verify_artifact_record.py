"""Tests for verify_artifact_record gate."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile

from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult


def test_missing_status_json() -> None:
    """AC-05.03.B: Verify returns failure when status.json missing."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "status.json does not exist" in result.error


def test_missing_status_md() -> None:
    """AC-05.03.B: Verify returns failure when status.md missing."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create status.json but not status.md
        (target_dir / "ST-05.subtask_03-status.json").write_text('{"files": []}')

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "status.md does not exist" in result.error


def test_missing_history_json() -> None:
    """AC-05.03.B: Verify returns failure when history.json missing."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create status files but not history
        (target_dir / "ST-05.subtask_03-status.json").write_text('{"files": []}')
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "history.json does not exist" in result.error


def test_missing_history_md() -> None:
    """AC-05.03.B: Verify returns failure when history.md missing."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create status and history.json but not history.md
        (target_dir / "ST-05.subtask_03-status.json").write_text('{"files": []}')
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "history.md does not exist" in result.error


def test_missing_context_summary() -> None:
    """AC-05.03.B: Verify returns failure when context-summary.md missing (if provided)."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create all required files except context-summary
        (target_dir / "ST-05.subtask_03-status.json").write_text('{"files": []}')
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        context_summary_path = (
            parent_spec_dir / "05-validation-gates-context-summary.md"
        )

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
                context_summary_path=context_summary_path,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "Context summary does not exist" in result.error


def test_no_artifacts_found() -> None:
    """AC-05.03.C: Verify returns failure when no artifacts found."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create all required files but empty status.json
        (target_dir / "ST-05.subtask_03-status.json").write_text('{"files": []}')
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "No artifacts found" in result.error


def test_promote_artifact_success() -> None:
    """AC-05.03.C: Verify artifact promotion succeeds and creates IMPLEMENTATION-LOG entry."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create all required files with recent timestamp
        (target_dir / "ST-05.subtask_03-status.json").write_text(
            '{"files": [{"path": "test.py", "timestamp": "'
            + datetime.now(timezone.utc).isoformat()
            + '"}]}'
        )
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        # Create a test Python file for AST parsing
        test_file = target_dir / "test.py"
        test_file.write_text(
            """
class TestClass:
    def test_something(self) -> None:
        pass
"""
        )

        log_path = parent_spec_dir / "05-validation-gates-IMPLEMENTATION-LOG.md"

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
                context_summary_path=None,
            )

            assert isinstance(result, GateResult)
            assert result.success is True
            assert log_path.exists()
            # Verify IMPLEMENTATION-LOG was created with artifact record data
            content = log_path.read_text()
            assert "ST-05.subtask_03" in content


def test_timestamp_freshness_check_stale() -> None:
    """AC-05.03.C: Verify stale timestamps (>24 hours) are rejected."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create status file with stale timestamp (>24 hours ago)
        stale_time = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        (target_dir / "ST-05.subtask_03-status.json").write_text(
            '{"files": [{"path": "test.py", "timestamp": "' + stale_time + '"}]}'
        )
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "No artifacts found" in result.error


def test_ast_parsing_extract_classes_and_methods() -> None:
    """AC-05.03.C: Verify AST parsing correctly extracts classes, methods, tests."""
    from pathlib import Path
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        # Create test Python file with various constructs - put in target dir
        target_dir = Path(tmpdir)
        test_file = target_dir / "test_ast.py"
        expected_test_path = str(test_file.absolute())
        test_file.write_text(
            """
class Priority:
    def __lt__(self, other) -> bool:
        pass
    
    def __eq__(self, other) -> bool:
        pass

def test_priority_high_less_than_medium() -> None:
    '''AC-00.1: Priority Enum with Ordering Semantics.'''
    pass
"""
        )

        # Create status file for the gate to scan
        (target_dir / "ST-05.subtask_03-status.json").write_text(
            '{"files": [{"path": "test_ast.py", "timestamp": "'
            + datetime.now(timezone.utc).isoformat()
            + '"}]}'
        )
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=st_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is True
            if result.details and "artifact_record" in result.details:
                artifact = result.details["artifact_record"]
                assert "Priority" in artifact.get("classes_added", [])
                # Verify test file path contains expected absolute path
                tests_added = artifact.get("tests_added", [])
                assert any(expected_test_path in t.get("file", "") for t in tests_added)


def test_extract_subtask_slug() -> None:
    """Verify _extract_subtask_slug correctly extracts slug from blueprint path."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "ST-05.subtask_03.artifact_record_promotion.md"

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
            _extract_subtask_slug,
        )

        slug = _extract_subtask_slug(temp_blueprint)
        assert slug == "ST-05.subtask_03.artifact_record_promotion"


def test_extract_parent_stem() -> None:
    """Verify _extract_parent_stem correctly extracts parent stem from blueprint path."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = (
            Path(tmpdir)
            / "ST-05-validation-gates"
            / "ST-05.subtask_03.artifact_record_promotion.md"
        )

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
            _extract_parent_stem,
        )

        stem = _extract_parent_stem(temp_blueprint)
        assert stem == "05-validation-gates"


def test_bidirectional_sync_creates_json() -> None:
    """AC-05.03.C: Verify bidirectional sync creates JSON file alongside MD."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create all required files with recent timestamp
        (target_dir / "ST-05.subtask_03-status.json").write_text(
            '{"files": [{"path": "test.py", "timestamp": "'
            + datetime.now(timezone.utc).isoformat()
            + '"}]}'
        )
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        # Create a test Python file for AST parsing
        test_file = target_dir / "test.py"
        test_file.write_text(
            """
class TestClass:
    def test_something(self) -> None:
        pass
"""
        )

        log_path = parent_spec_dir / "05-validation-gates-IMPLEMENTATION-LOG.md"

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
                context_summary_path=None,
            )

            assert isinstance(result, GateResult)
            assert result.success is True

            # Verify JSON file created alongside MD
            json_log_path = Path(str(log_path).replace(".md", ".json"))
            assert json_log_path.exists()


def test_no_context_summary_optional() -> None:
    """Verify gate passes when context_summary_path is None."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create all required files with recent timestamp
        (target_dir / "ST-05.subtask_03-status.json").write_text(
            '{"files": [{"path": "test.py", "timestamp": "'
            + datetime.now(timezone.utc).isoformat()
            + '"}]}'
        )
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        # Create a test Python file for AST parsing
        test_file = target_dir / "test.py"
        test_file.write_text(
            """
class TestClass:
    def test_something(self) -> None:
        pass
"""
        )

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
                context_summary_path=None,  # Optional parameter not provided
            )

            assert isinstance(result, GateResult)
            assert result.success is True


def test_empty_files_list_no_artifacts() -> None:
    """Verify gate fails when status.json has empty files list."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create all required files but with empty files list
        (target_dir / "ST-05.subtask_03-status.json").write_text('{"files": []}')
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False
            assert "No artifacts found" in result.error


def test_malformed_status_json() -> None:
    """Verify gate handles malformed JSON gracefully."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create status.json with malformed JSON
        (target_dir / "ST-05.subtask_03-status.json").write_text(
            '{"files": invalid json}'
        )
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is False


def test_timestamp_freshness_check_valid() -> None:
    """Verify gate passes with fresh timestamps (<24 hours)."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create status file with fresh timestamp (1 hour ago)
        fresh_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        (target_dir / "ST-05.subtask_03-status.json").write_text(
            '{"files": [{"path": "test.py", "timestamp": "' + fresh_time + '"}]}'
        )
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        # Create a test Python file for AST parsing
        test_file = target_dir / "test.py"
        test_file.write_text(
            """
class TestClass:
    def test_something(self) -> None:
        pass
"""
        )

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is True


def test_files_modified_not_created() -> None:
    """Verify gate correctly identifies modified files vs created files."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as tmpdir:
        st_dir = Path(tmpdir) / "ST-05-validation-gates"
        st_dir.mkdir()
        temp_blueprint = st_dir / "ST-05.subtask_03.artifact_record_promotion.md"
        temp_blueprint.write_text("## Progress Tracker\n- [x] AC-01.1")

        target_dir = Path(tmpdir)
        parent_spec_dir = Path(tmpdir)

        # Create status file with stale timestamp (modified file)
        stale_time = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        fresh_time = datetime.now(timezone.utc).isoformat()

        json_content = f"""{{
            "files": [
                {{"path": "old_file.py", "timestamp": "{stale_time}"}},
                {{"path": "new_file.py", "timestamp": "{fresh_time}"}}
            ]
        }}"""
        (target_dir / "ST-05.subtask_03-status.json").write_text(json_content)
        (target_dir / "ST-05.subtask_03-status.md").write_text("# Status")
        (target_dir / "ST-05.subtask_03-history.json").write_text('{"attempts": []}')
        (target_dir / "ST-05.subtask_03-history.md").write_text("# History")

        # Create both files - old one should be modified, new one created
        old_file = target_dir / "old_file.py"
        old_file.write_text("class OldClass:\n    pass\n")

        new_file = target_dir / "new_file.py"
        new_file.write_text(
            """
class NewClass:
    def test_new(self) -> None:
        pass
"""
        )

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record._extract_subtask_slug"
        ) as mock_slug:
            mock_slug.return_value = "ST-05.subtask_03"

            from opencode_pipelines.blueprint_implementer.steps.gates.verify_artifact_record import (
                verify_artifact_record,
            )

            result = verify_artifact_record(
                blueprint_path=temp_blueprint,
                target_dir=target_dir,
                parent_spec_dir=parent_spec_dir,
            )

            assert isinstance(result, GateResult)
            assert result.success is True

            # Verify new file was created (has artifacts)
            if result.details and "artifact_record" in result.details:
                artifact = result.details["artifact_record"]
                assert "new_file.py" in artifact.get("files_created", [])
