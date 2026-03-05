# Pipeline Configuration

from dataclasses import dataclass, field


@dataclass
class Settings:
    """Pipeline settings container."""

    pass


@dataclass
class PipelineConfiguration:
    """Configuration for a specific pipeline type."""

    name: str
    step_sequence: list[str] = field(default_factory=list)
    agent_mappings: dict[str, str] = field(default_factory=dict)
    default_settings: dict[str, object] = field(default_factory=dict)

    def get_agent_for_step(self, step_slug: str) -> str | None:
        """Get the agent name for a specific step."""
        return self.agent_mappings.get(step_slug)

    def get_setting(self, key: str, default: object | None = None) -> object:
        """Get a specific setting value."""
        return self.default_settings.get(key, default)
