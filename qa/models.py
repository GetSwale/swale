from dataclasses import dataclass, field
from opencode_pipelines.core.types import PlanStatus, ImplementationStatus, ValidationStatus

@dataclass(frozen=False)
class QAMetadata:
    plan_status: PlanStatus = PlanStatus("DRAFT")
    implementation_status: ImplementationStatus = ImplementationStatus("NOT_STARTED")
    validation_status: ValidationStatus = ValidationStatus("NOT_STARTED")
    # Loop counters previously in dynamic_fields
    strategic_iteration: int = 1
    tactical_iteration: int = 1
    strategic_max_loops: int = 2
    tactical_max_loops: int = 3

    def to_dict(self) -> dict:
        return {
            "plan_status": self.plan_status,
            "implementation_status": self.implementation_status,
            "validation_status": self.validation_status,
            "strategic_iteration": self.strategic_iteration,
            "tactical_iteration": self.tactical_iteration,
            "strategic_max_loops": self.strategic_max_loops,
            "tactical_max_loops": self.tactical_max_loops,
        }
