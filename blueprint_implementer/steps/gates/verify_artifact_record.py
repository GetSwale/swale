"""verify_artifact_record gate implementation for artifact promotion.

See 05-validation-gates.md Section 2.5 for API specification.

This gate validates per-subtask tracking files exist, scans filesystem for artifacts,
and promotes validated records to global IMPLEMENTATION-LOG via bidirectional JSON↔MD sync.
"""

import ast
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import TypedDict

from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult
from opencode_pipelines.blueprint_implementer.models.implementation_log import (
    ImplementationArtifactRecord,
)
from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility


def verify_artifact_record(
    blueprint_path: Path,
    target_dir: Path,
    parent_spec_dir: Path,
    context_summary_path: Path | None = None,
) -> GateResult:
    """Verify per-subtask status/history files exist and promote validated records to IMPLEMENTATION-LOG.

    Per dual-track artifact tracking architecture:
        - Per-subtrack tracking (`-{subtask-filename}-status.json/.md`, `-history.json/.md`) preserves iteration history for debugging
        - Global `{PARENT_STEM}-IMPLEMENTATION-LOG.md` is append-only, written by pipeline AFTER Gate 4 passes using verified artifact records

    This gate validates:
        1. Per-subtask status files exist (JSON + MD formats)
        2. Per-subtask history files exist (JSON + MD formats) for retry tracking
        3. Context summary file exists if provided (`{PARENT_STEM}-context-summary.md`)
        4. Promotes validated artifact records to global IMPLEMENTATION-LOG

    Args:
        blueprint_path: Path to subtask blueprint file
        target_dir: Directory containing status/history files
        parent_spec_dir: Parent spec's containing directory (where IMPLEMENTATION-LOG lives)
        context_summary_path: Optional path to `{PARENT_STEM}-context-summary.md`

    Returns:
        GateResult with success=True if all validations pass AND artifact record created, False otherwise

    Validation Steps:
        1. Verify per-subtask status.json/.md files exist
        2. Verify per-subtask history.json/.md files exist
        3. Verify context-summary.md exists (if provided)
        4. Scan filesystem for verified artifacts using status.json as source of truth; extracts classes/methods/tests via AST parsing
        5. Create artifact record from scan results
        6. Promote validated record to global IMPLEMENTATION-LOG via core parser utility
    """

    subtask_slug = _extract_subtask_slug(blueprint_path)
    status_json_path = target_dir / f"{subtask_slug}-status.json"
    status_md_path = target_dir / f"{subtask_slug}-status.md"

    if not status_json_path.exists():
        return GateResult(
            success=False,
            error="Per-subtask status.json does not exist — agent failed to create tracking files",
            details={"missing_files": [str(status_json_path)]},
        )

    if not status_md_path.exists():
        return GateResult(
            success=False,
            error="Per-subtask status.md does not exist — agent failed to create tracking files",
            details={"missing_files": [str(status_md_path)]},
        )

    history_json_path = target_dir / f"{subtask_slug}-history.json"
    history_md_path = target_dir / f"{subtask_slug}-history.md"

    if not history_json_path.exists():
        return GateResult(
            success=False,
            error="Per-subtask history.json does not exist — agent failed to create tracking files",
            details={"missing_files": [str(history_json_path)]},
        )

    if not history_md_path.exists():
        return GateResult(
            success=False,
            error="Per-subtask history.md does not exist — agent failed to create tracking files",
            details={"missing_files": [str(history_md_path)]},
        )

    if context_summary_path and not context_summary_path.exists():
        return GateResult(
            success=False,
            error=f"Context summary does not exist — bp-st-gen failed to create {context_summary_path}",
            details={"missing_files": [str(context_summary_path)]},
        )

    artifact_record = _scan_filesystem_for_artifacts(
        blueprint_path=blueprint_path,
        target_dir=target_dir,
        status_json_path=status_json_path,
    )

    if not artifact_record.files_created and not artifact_record.files_modified:
        return GateResult(
            success=False,
            error="No artifacts found — agent may have failed to create any files",
            details={"artifact_record": _artifact_record_to_dict(artifact_record)},
        )

    implementation_log_path = (
        parent_spec_dir
        / f"{_extract_parent_stem(blueprint_path)}-IMPLEMENTATION-LOG.md"
    )

    if not _promote_artifact_to_log(
        artifact_record=artifact_record,
        log_path=implementation_log_path,
        status_json_path=status_json_path,
    ):
        return GateResult(
            success=False,
            error=f"Failed to promote artifact record to IMPLEMENTATION-LOG at {implementation_log_path}",
            details={"log_path": str(implementation_log_path)},
        )

    return GateResult(
        success=True,
        details={
            "artifact_record": _artifact_record_to_dict(artifact_record),
            "implementation_log_path": str(implementation_log_path),
        },
    )


def _extract_subtask_slug(blueprint_path: Path) -> str:
    """Extract subtask slug from blueprint filename.

    Example:
        Input:  ".opencode/pipelines/tasks/blueprint-implementer/ST-03.subtask_00.some-topic.md"
        Output: "ST-03.subtask_00"
    """
    return blueprint_path.stem.replace(".md", "")


def _extract_parent_stem(blueprint_path: Path) -> str:
    """Extract parent spec stem from blueprint filename.

    Example:
        Input:  ".opencode/pipelines/tasks/blueprint-implementer/ST-03.subtask_00.some-topic.md"
        Output: "03-loop-strategy-retry-queue" (from parent directory name)

    Note: This is heuristic-based; actual implementation may need refinement based on naming conventions.
    """
    parts = blueprint_path.parts
    for _i, part in enumerate(parts):
        if part.startswith("ST-"):
            return part[3:]
    raise ValueError(
        f"Cannot extract parent stem from blueprint path: {blueprint_path}"
    )


def _scan_filesystem_for_artifacts(
    blueprint_path: Path, target_dir: Path, status_json_path: Path
) -> ImplementationArtifactRecord:
    """Scan filesystem to discover verified artifacts created by agent.

    Uses status.json to determine which files were created/modified during this run.
    Parses Python files to extract classes, methods, and test functions added.

    Returns:
        ArtifactRecord with discovered artifacts

    Algorithm:
        1. Load status.json to get file list from last attempt
        2. For each file in list:
           a. If new file → add to files_created
           b. If existing file → add to files_modified
        3. Parse Python AST for each file to extract classes, methods, tests
        4. Return ArtifactRecord with all discovered artifacts
    """
    try:
        with status_json_path.open(encoding="utf-8") as f:
            status_data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return ImplementationArtifactRecord(
            artifact_id=_extract_subtask_slug(blueprint_path),
            artifact_type="subtask_completion",
            source_subtask=_extract_subtask_slug(blueprint_path),
            file_path=str(blueprint_path),
            validation_status="validated",
            validated_at=datetime.now(timezone.utc).isoformat(),
            dependencies=[],
            description=f"Subtask {_extract_subtask_slug(blueprint_path)} completion artifact",
            timestamp=datetime.now(timezone.utc).isoformat(),
            subtask_slug=_extract_subtask_slug(blueprint_path),
            files_created=[],
            files_modified=[],
            classes_added=[],
            methods_added=[],
            tests_added=[],
        )

    files_created: list[str] = []
    files_modified: list[str] = []
    classes_added: list[str] = []
    methods_added: list[str] = []
    tests_added: list[dict[str, str]] = []

    for file_info in status_data.get("files", []):
        file_path = target_dir / file_info["path"]

        if not file_path.exists():
            continue

        is_new = _is_recent_entry(file_info.get("timestamp", ""))

        if is_new:
            files_created.append(str(file_path.relative_to(target_dir)))
        else:
            files_modified.append(str(file_path.relative_to(target_dir)))

        if file_path.suffix == ".py":
            ast_data = _parse_python_file_for_artifacts(file_path)
            for class_item in ast_data["classes"]:
                classes_added.append(class_item)
            for method_item in ast_data["methods"]:
                methods_added.append(method_item)
            for test_item in ast_data["tests"]:
                if isinstance(test_item, dict):
                    tests_added.append(
                        {
                            "file": str(test_item.get("file", "")),
                            "function": str(test_item.get("function", "")),
                        }
                    )

    timestamp = datetime.now(timezone.utc).isoformat()

    return ImplementationArtifactRecord(
        artifact_id=_extract_subtask_slug(blueprint_path),
        artifact_type="subtask_completion",
        source_subtask=_extract_subtask_slug(blueprint_path),
        file_path=str(blueprint_path),
        validation_status="validated",
        validated_at=timestamp,
        dependencies=[],
        description=f"Subtask {_extract_subtask_slug(blueprint_path)} completion artifact",
        timestamp=timestamp,
        subtask_slug=_extract_subtask_slug(blueprint_path),
        files_created=files_created,
        files_modified=files_modified,
        classes_added=classes_added,
        methods_added=methods_added,
        tests_added=tests_added,
    )


class ASTParseResult(TypedDict):
    """Typed dictionary for AST parsing results."""

    classes: list[str]
    methods: list[str]
    tests: list[dict[str, str]]


def _parse_python_file_for_artifacts(file_path: Path) -> ASTParseResult:
    """Parse Python file AST to extract classes, methods, and test functions.

    Returns:
        Dict with keys: "classes", "methods", "tests"
    """
    content = file_path.read_text(encoding="utf-8")
    tree = ast.parse(content, filename=str(file_path))

    classes: list[str] = []
    methods: list[str] = []
    tests: list[dict[str, str]] = []

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self._in_class = False
            self._class_name: str | None = None

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            classes.append(node.name)
            old_in_class = self._in_class
            old_class_name = self._class_name
            self._in_class = True
            self._class_name = node.name
            self.generic_visit(node)
            self._in_class = old_in_class
            self._class_name = old_class_name

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            if self._in_class and self._class_name:
                method_name = f"{self._class_name}.{node.name}"
                methods.append(method_name)
            else:
                if node.name.startswith("test_"):
                    tests.append(
                        {
                            "file": str(file_path.absolute()),
                            "function": node.name,
                        }
                    )
            self.generic_visit(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            if self._in_class and self._class_name:
                method_name = f"{self._class_name}.{node.name}"
                methods.append(method_name)
            else:
                if node.name.startswith("test_"):
                    tests.append(
                        {
                            "file": str(file_path.absolute()),
                            "function": node.name,
                        }
                    )
            self.generic_visit(node)

    visitor = Visitor()
    visitor.visit(tree)

    return ASTParseResult(classes=classes, methods=methods, tests=tests)


def _is_recent_entry(timestamp_str: str) -> bool:
    """Check if artifact record timestamp is recent (within last run window).

    Args:
        timestamp_str: ISO-8601 timestamp from artifact record

    Returns:
        True if timestamp is within last 24 hours, False otherwise

    Rationale:
        Stale timestamps indicate agent may have created status files before implementing
        current subtask (e.g., from previous run or manual edit). Freshness check ensures
        we're validating the right entry.
    """
    if not timestamp_str:
        return True

    try:
        timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        now = datetime.now(tz=timestamp.tzinfo)

        return (now - timestamp) < timedelta(hours=24)
    except (ValueError, AttributeError):
        return True


def _promote_artifact_to_log(
    artifact_record: ImplementationArtifactRecord,
    log_path: Path,
    status_json_path: Path,
) -> bool:
    """Promote validated artifact record to global IMPLEMENTATION-LOG.

    Per dual-track architecture:
        - Agents write local history.md only (Step 7)
        - Pipeline Gate 4 promotes validated records to global log after all gates pass

    Uses core parser utility for bidirectional JSON↔MD conversion:
        1. Convert ArtifactRecord dict → MD format
        2. Append MD entry to IMPLEMENTATION-LOG
        3. Save both formats via parser utility (keep in sync)

    Args:
        artifact_record: Validated artifact record from filesystem scan
        log_path: Path to parent-level IMPLEMENTATION-LOG.md
        status_json_path: Path to per-subtask status.json

    Returns:
        True if promotion successful, False otherwise

    Implementation Log Entry Format:
        ## {timestamp} — {subtask_slug}

        ### Files Created/Modified
        - `{file_path}` (created)
        - ...

        ### Classes/Dataclasses/Enums Added
        - `{ClassName}`
        - ...

        ### Methods and Functions Added
        - `_function_name()`
        - ...

        ### Tests Added
        - `test_file.py` (created)
          - `test_function_name()`
          - ...
    """
    md_entry = MarkdownParserUtility.artifact_record_to_markdown(artifact_record)

    log_path.parent.mkdir(parents=True, exist_ok=True)

    with log_path.open("a", encoding="utf-8") as f:
        f.write("\n\n---\n\n")
        f.write(md_entry)

    MarkdownParserUtility.save_bidirectional(
        md_path=log_path, json_data=artifact_record.to_dict()
    )

    return True


def _artifact_record_to_dict(record: ImplementationArtifactRecord) -> dict[str, object]:
    """Convert ArtifactRecord to dictionary for GateResult details."""
    return {
        "artifact_id": record.artifact_id,
        "timestamp": record.timestamp,
        "subtask_slug": record.subtask_slug,
        "files_created": list(record.files_created),
        "files_modified": list(record.files_modified),
        "classes_added": list(record.classes_added),
        "methods_added": list(record.methods_added),
        "tests_added": [dict(t) for t in record.tests_added],
    }
