# Pipeline Configuration

from dataclasses import dataclass
from typing import List, Dict, Any, Optional

@dataclass
class PipelineConfiguration:
    """Configuration for a specific pipeline type."""
    
    name: str
    step_sequence: List[str]
    agent_mappings: Dict[str, str]
    default_settings: Dict[str, Any]
    
    def __post_init__(self) -> None:
        if not self.step_sequence:
            self.step_sequence = []
        if not self.agent_mappings:
            self.agent_mappings = {}
        if not self.default_settings:
            self.default_settings = {}
    
    def get_agent_for_step(self, step_slug: str) -> Optional[str]:
        """Get the agent name for a specific step."""
        return self.agent_mappings.get(step_slug)
    
    def get_setting(self, key: str, default: Any = None) -> Any:
        """Get a specific setting value."""
        return self.default_settings.get(key, default)