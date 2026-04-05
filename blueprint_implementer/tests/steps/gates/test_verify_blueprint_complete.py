"""Tests for verify_blueprint_complete gate (AC-05.02.A-D).

TDD Red Phase: Write failing tests first before implementation.
"""

import json
from pathlib import Path
import tempfile
from unittest.mock import MagicMock, patch


def test_uncheck_failed_ac() -> None:
    """AC-05.02.A, AC-05.02.B: Verify checkbox changed from [x] to [ ] when validation fails."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("""# Test Blueprint

## Progress Tracker
- [x] **AC-01.1**: Some feature implemented (agent claimed completion)

## Signoff Section
- [ ] **AC-01.1** verified — Feature has correct behavior
""")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac = MagicMock()
            mock_ac.id = MagicMock()
            mock_ac.id.__str__ = lambda self: "AC-01.1"
            mock_ac.marked_complete = True
            mock_ac.test_file_path = None

            mock_result = MagicMock()
            mock_result.acs = [mock_ac]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = []
            mock_parser.return_value.parse.return_value = mock_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass"
            ) as mock_tests:
                with patch(
                    "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_type_safety"
                ) as mock_types:
                    mock_tests.return_value.success = False
                    mock_tests.return_value.error = "pytest failed"
                    mock_types.return_value.success = True

                    from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                        verify_blueprint_complete,
                    )

                    audit_log_path = Path(tmpdir) / "test_audit.md"
                    result = verify_blueprint_complete(
                        blueprint_path=temp_blueprint,
                        target_dir=Path(tmpdir),
                        audit_log_path=audit_log_path,
                    )

                    assert result.success is False
                    content = temp_blueprint.read_text()
                    assert "- [ ] **AC-01.1**" in content


def test_cascade_uncheck_dependent_signoffs() -> None:
    """AC-05.02.B: Verify sign-off items referencing failed ACs are also unchecked."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("""# Test Blueprint

## Progress Tracker
- [x] **AC-01.1**: Parent feature (agent claimed completion)

## Signoff Section
- [x] **AC-01.1** verified — Feature has correct behavior
""")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac = MagicMock()
            mock_ac.id = MagicMock()
            mock_ac.id.__str__ = lambda self: "AC-01.1"
            mock_ac.marked_complete = True

            mock_signoff = MagicMock()
            mock_signoff.description = "AC-01.1 verified — Feature has correct behavior"
            mock_signoff.marked_complete = True
            mock_signoff.referenced_ac_ids = [mock_ac.id]

            mock_result = MagicMock()
            mock_result.acs = [mock_ac]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = [mock_signoff]
            mock_parser.return_value.parse.return_value = mock_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass"
            ) as mock_tests:
                with patch(
                    "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_type_safety"
                ) as mock_types:
                    mock_tests.return_value.success = False
                    mock_tests.return_value.error = "pytest failed"
                    mock_types.return_value.success = True

                    from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                        verify_blueprint_complete,
                    )

                    audit_log_path = Path(tmpdir) / "test_audit.md"
                    result = verify_blueprint_complete(
                        blueprint_path=temp_blueprint,
                        target_dir=Path(tmpdir),
                        audit_log_path=audit_log_path,
                    )

                    assert result.success is False
                    content = temp_blueprint.read_text()
                    assert "- [ ] **AC-01.1** verified" in content


def test_audit_log_format() -> None:
    """AC-05.02.C: Verify audit log entries have required schema fields."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text(
            "## Progress Tracker\n- [x] **AC-01.1**: Some feature"
        )

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac = MagicMock()
            mock_ac.id = MagicMock()
            mock_ac.id.__str__ = lambda self: "AC-01.1"
            mock_ac.marked_complete = True

            mock_result = MagicMock()
            mock_result.acs = [mock_ac]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = []
            mock_parser.return_value.parse.return_value = mock_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass"
            ) as mock_tests:
                mock_tests.return_value.success = False
                mock_tests.return_value.error = "pytest failed"

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                    verify_blueprint_complete,
                )

                audit_log_path = Path(tmpdir) / "test_audit.md"
                result = verify_blueprint_complete(
                    blueprint_path=temp_blueprint,
                    target_dir=Path(tmpdir),
                    audit_log_path=audit_log_path,
                )

                md_content = audit_log_path.read_text()
                assert "State Change" in md_content
                assert "AC-01.1" in md_content
                assert "[x]" in md_content
                assert "[ ]" in md_content

                json_path = audit_log_path.with_suffix(".json")
                with open(json_path, encoding="utf-8") as f:
                    entries = json.load(f)

                assert len(entries) > 0
                entry = entries[0]
                assert "ac_id" in entry
                assert "marked_complete_before" in entry
                assert "marked_complete_after" in entry
                assert "mismatch" in entry
                assert "validation_error" in entry
                assert "timestamp" in entry


def test_all_acs_pass_no_changes() -> None:
    """Gate passes when all marked-complete ACs pass validation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("""# Test Blueprint

## Progress Tracker
- [x] **AC-01.1**: Feature implemented correctly
""")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac = MagicMock()
            mock_ac.id = MagicMock()
            mock_ac.id.__str__ = lambda self: "AC-01.1"
            mock_ac.marked_complete = True

            mock_result = MagicMock()
            mock_result.acs = [mock_ac]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = []
            mock_parser.return_value.parse.return_value = mock_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass"
            ) as mock_tests:
                with patch(
                    "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_type_safety"
                ) as mock_types:
                    mock_tests.return_value.success = True
                    mock_types.return_value.success = True

                    from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                        verify_blueprint_complete,
                    )

                    audit_log_path = Path(tmpdir) / "test_audit.md"
                    result = verify_blueprint_complete(
                        blueprint_path=temp_blueprint,
                        target_dir=Path(tmpdir),
                        audit_log_path=audit_log_path,
                    )

                    assert result.success is True
                    content = temp_blueprint.read_text()
                    assert "- [x] **AC-01.1**" in content


def test_mixed_acs_some_fail() -> None:
    """Gate fails when some but not all marked-complete ACs fail validation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("""# Test Blueprint

## Progress Tracker
- [x] **AC-01.1**: First feature (will pass)
- [x] **AC-02.1**: Second feature (will fail)
""")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac_01 = MagicMock()
            mock_ac_01.id = MagicMock()
            mock_ac_01.id.__str__ = lambda self: "AC-01.1"
            mock_ac_01.marked_complete = True

            mock_ac_02 = MagicMock()
            mock_ac_02.id = MagicMock()
            mock_ac_02.id.__str__ = lambda self: "AC-02.1"
            mock_ac_02.marked_complete = True

            mock_result = MagicMock()
            mock_result.acs = [mock_ac_01, mock_ac_02]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = []
            mock_parser.return_value.parse.return_value = mock_result

            call_count = 0

            def mock_tests_side_effect(*args, **kwargs) -> MagicMock:
                nonlocal call_count
                call_count += 1
                result = MagicMock()
                if call_count == 1:
                    result.success = True
                    result.error = None
                else:
                    result.success = False
                    result.error = "pytest failed for AC-02.1"
                return result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass",
                side_effect=mock_tests_side_effect,
            ):
                with patch(
                    "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_type_safety"
                ) as mock_types:
                    mock_types.return_value.success = True

                    from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                        verify_blueprint_complete,
                    )

                    audit_log_path = Path(tmpdir) / "test_audit.md"
                    result = verify_blueprint_complete(
                        blueprint_path=temp_blueprint,
                        target_dir=Path(tmpdir),
                        audit_log_path=audit_log_path,
                    )

                    assert result.success is False


def test_unchecked_acs_ignored() -> None:
    """Gate ignores ACs that are not marked as complete."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("""# Test Blueprint

## Progress Tracker
- [ ] **AC-01.1**: Feature not yet implemented
""")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac = MagicMock()
            mock_ac.id = MagicMock()
            mock_ac.id.__str__ = lambda self: "AC-01.1"
            mock_ac.marked_complete = False

            mock_result = MagicMock()
            mock_result.acs = [mock_ac]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = []
            mock_parser.return_value.parse.return_value = mock_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass"
            ) as mock_tests:
                with patch(
                    "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_type_safety"
                ) as mock_types:
                    mock_tests.return_value.success = True
                    mock_types.return_value.success = True

                    from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                        verify_blueprint_complete,
                    )

                    audit_log_path = Path(tmpdir) / "test_audit.md"
                    result = verify_blueprint_complete(
                        blueprint_path=temp_blueprint,
                        target_dir=Path(tmpdir),
                        audit_log_path=audit_log_path,
                    )

                    assert result.success is True


def test_type_safety_failure_only() -> None:
    """Gate fails when type safety check fails but tests pass."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text("""# Test Blueprint

## Progress Tracker
- [x] **AC-01.1**: Feature implemented (tests pass, types fail)
""")

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac = MagicMock()
            mock_ac.id = MagicMock()
            mock_ac.id.__str__ = lambda self: "AC-01.1"
            mock_ac.marked_complete = True

            mock_result = MagicMock()
            mock_result.acs = [mock_ac]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = []
            mock_parser.return_value.parse.return_value = mock_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass"
            ) as mock_tests:
                with patch(
                    "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_type_safety"
                ) as mock_types:
                    mock_tests.return_value.success = True
                    mock_types.return_value.success = False
                    mock_types.return_value.error = "mypy errors found"

                    from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                        verify_blueprint_complete,
                    )

                    audit_log_path = Path(tmpdir) / "test_audit.md"
                    result = verify_blueprint_complete(
                        blueprint_path=temp_blueprint,
                        target_dir=Path(tmpdir),
                        audit_log_path=audit_log_path,
                    )

                    assert result.success is False


def test_json_audit_entry_schema() -> None:
    """AC-05.02.C: Verify JSON audit entry has all required fields with correct types."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_blueprint = Path(tmpdir) / "test_blueprint.md"
        temp_blueprint.write_text(
            "## Progress Tracker\n- [x] **AC-01.1**: Some feature"
        )

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.BlueprintParser"
        ) as mock_parser:
            mock_ac = MagicMock()
            mock_ac.id = MagicMock()
            mock_ac.id.__str__ = lambda self: "AC-01.1"
            mock_ac.marked_complete = True

            mock_result = MagicMock()
            mock_result.acs = [mock_ac]
            mock_result.signoff_section = MagicMock()
            mock_result.signoff_section.items = []
            mock_parser.return_value.parse.return_value = mock_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete.verify_tests_pass"
            ) as mock_tests:
                mock_tests.return_value.success = False
                mock_tests.return_value.error = "pytest failed"

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
                    verify_blueprint_complete,
                )

                audit_log_path = Path(tmpdir) / "test_audit.md"
                result = verify_blueprint_complete(
                    blueprint_path=temp_blueprint,
                    target_dir=Path(tmpdir),
                    audit_log_path=audit_log_path,
                )

                json_path = audit_log_path.with_suffix(".json")
                with open(json_path, encoding="utf-8") as f:
                    entries = json.load(f)

                entry = entries[0]

                assert isinstance(entry["ac_id"], str) or entry["ac_id"] is None
                assert isinstance(entry["marked_complete_before"], bool)
                assert isinstance(entry["marked_complete_after"], bool)
                assert isinstance(entry["mismatch"], bool)
                assert isinstance(entry["validation_error"], str)
                assert isinstance(entry["timestamp"], str)
