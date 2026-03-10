"""SignoffCascade component for bidirectional state synchronization.

This module implements the cascade logic that unchecks dependent sign-off items
when parent ACs fail validation, ensuring agents have visibility into what's
missing for subsequent retry attempts.

Import Path:
    from opencode_pipelines.blueprint_implementer.validators.signoff_cascade import (
        build_dependency_graph,
        cascade_uncheck_dependent_signoffs,
    )
"""

from dataclasses import dataclass

from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
    BlueprintAC,
    CanonicalACID,
    SignoffItem,
    SignoffSection,
)


@dataclass(frozen=False)
class CascadeChange:
    """Record of a cascade sign-off uncheck."""

    description: str
    """Sign-off item description (for human-readable audit trail)."""

    before: str
    """Checkbox state before change ("[x]")."""

    after: str
    """Checkbox state after change ("[ ]")."""

    reason: str
    """Reason for cascade uncheck (e.g., "Parent AC-00.3 validation failed")."""

    item_type: str = "signoff"
    """Always "signoff" for cascade changes (AC unchecked is separate)."""


__all__ = [
    "CascadeChange",
    "build_dependency_graph",
    "cascade_uncheck_dependent_signoffs",
]


def build_dependency_graph(
    signoff_section: SignoffSection,
    acs: list[BlueprintAC],
) -> dict[CanonicalACID, list[SignoffItem]]:
    """Build dependency graph mapping ACs → dependent sign-off items.

    Args:
        signoff_section: Parsed SignoffSection from blueprint
        acs: List of BlueprintAC instances

    Returns:
        Dict mapping CanonicalACID → list of SignoffItems that reference it

    Algorithm:
        1. For each sign-off item, extract referenced AC IDs from description
           (see [`04-blueprint-parser.md`](./04-blueprint-parser.md#42-signoff-item-parsing))
        2. Build reverse mapping: AC ID → list of sign-offs referencing it
        3. Return dependency graph

    Example:
        Input:
            SignoffItem(description="AC-00.1 verified", referenced_ac_ids=[CanonicalACID(0, "1")])

        Output:
            {
                CanonicalACID(0, "1"): [SignoffItem(...)],
                ...
            }
    """

    dependency_graph: dict[CanonicalACID, list[SignoffItem]] = {}

    for ac in acs:
        dependency_graph[ac.id] = []

    for signoff in signoff_section.items:
        for referenced_ac_id in signoff.referenced_ac_ids:
            if referenced_ac_id in dependency_graph:
                dependency_graph[referenced_ac_id].append(signoff)

    return dependency_graph


def cascade_uncheck_dependent_signoffs(
    signoff_section: SignoffSection,
    failed_ac_ids: list[CanonicalACID],
) -> list[CascadeChange]:
    """Compute cascade unchecks for dependent sign-off items.

    Args:
        signoff_section: Parsed SignoffSection from blueprint
        failed_ac_ids: List of CanonicalACID instances that failed validation

    Returns:
        List of CascadeChange records for audit trail

    Algorithm:
        1. Build dependency graph (AC → dependent sign-offs)
        2. For each failed AC:
           a. Find all sign-off items referencing it
           b. For each referenced sign-off marked complete:
              - Create CascadeChange record ([x] → [ ])
        3. Return list of all cascade changes

    Side Effects:
        NONE - This function is pure and does not modify files.
        File persistence is handled automatically by CheckpointMiddleware
        via executor's after_step hooks when this gate completes.

    Example Flow:
        Input:
            failed_ac_ids = [CanonicalACID(0, "3")]
            SignoffItem(description="AC-00.3 verified", marked_complete=True)

        Action:
            - Find sign-off referencing AC-00.3
            - Create CascadeChange record
            - Return list for audit logging

        Output:
            [CascadeChange(
                item_type="signoff",
                description="AC-00.3 verified",
                before="[x]",
                after="[ ]",
                reason="Parent AC-00.3 validation failed"
            )]
    """

    changes: list[CascadeChange] = []

    acs_for_graph = [
        BlueprintAC(id=ac_id, description="", marked_complete=False, raw_id="")
        for ac_id in failed_ac_ids
    ]
    dependency_graph = build_dependency_graph(signoff_section, acs_for_graph)

    for failed_ac_id in failed_ac_ids:
        dependent_signoffs = dependency_graph.get(failed_ac_id, [])

        for signoff in dependent_signoffs:
            if not signoff.marked_complete:
                continue

            change = CascadeChange(
                item_type="signoff",
                description=signoff.description,
                before="[x]",
                after="[ ]",
                reason=f"Parent AC {failed_ac_id} validation failed",
            )

            changes.append(change)

    return changes
