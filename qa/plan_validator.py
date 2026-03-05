# QA-specific Plan Validation

"""QA layer: Validation logic specific to testing and implementation plans."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class QASchema:
    """Standard schema for the QA pipeline.

    Maps fields like 'Implementation status' and 'Validation status' to the
    standard PipelineState attributes.
    """

    @property
    def field_mapping(self) -> dict[str, str]:
        return {
            "plan_status": "Plan status",
            "implementation_status": "Implementation status",
            "validation_status": "Validation status",
            "loop_count": "Loop count",
            "last_action": "Last action",
            "requires_human_review": "Requires human review",
        }

    @property
    def required_sections(self) -> list[str]:
        return ["## Pipeline State", "## Summary", "## Activity Log"]


def validate_qa_plan_features(plan: Path, text: str) -> tuple[bool, list[str]]:
    """QA-specific validation checks.

    Checks for:
      - Summary gap count present
      - Required sections: '## Summary'
    """
    failures = []

    # Summary gap count must be present
    summary_match = re.search(r"Total gaps identified:\s*(\d+)", text)
    if not summary_match:
        failures.append("Summary is missing 'Total gaps identified' count")
    elif int(summary_match.group(1)) == 0:
        has_existing_tests = (
            re.search(r"- \[[x]\]", text, re.IGNORECASE) is not None
            or re.search(r"### Existing Tests\s*\n(?!.*None identified)", text)
            is not None
        )
        if not has_existing_tests:
            failures.append(
                "Summary reports 0 gaps and no existing tests were identified — "
                "verify the planner did not skip analysis"
            )

    return len(failures) == 0, failures
