# Pipeline Manager for Dynamic Pipeline Registration

from typing import Dict, Optional
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from opencode_pipelines.core.plan import BasePipeline


class PipelineManager:
    """Manages multiple pipeline types and their configurations."""
    
    def __init__(self) -> None:
        self.pipelines: Dict[str, type] = {}
        self.configurations: Dict[str, PipelineConfiguration] = {}
    
    def register_pipeline(self, name: str, pipeline_class: type, config: PipelineConfiguration = None) -> None:
        """Register a new pipeline type."""
        self.pipelines[name] = pipeline_class
        if config:
            self.configurations[name] = config
    
    def get_pipeline(self, name: str) -> Optional[type]:
        """Get a registered pipeline class."""
        return self.pipelines.get(name)
    
    def get_configuration(self, name: str) -> Optional[PipelineConfiguration]:
        """Get configuration for a pipeline."""
        return self.configurations.get(name)
    
    def create_pipeline(self, name: str, **kwargs) -> "BasePipeline[Any]":
        """Create an instance of a registered pipeline."""
        pipeline_class = self.get_pipeline(name)
        if not pipeline_class:
            raise ValueError(f"Pipeline '{name}' not registered")
        
        # Create pipeline with any provided configuration
        config = self.get_configuration(name)
        if config:
            kwargs['config'] = config
        
        return pipeline_class(**kwargs)
    
    def list_pipelines(self) -> list[str]:
        """List all registered pipeline names."""
        return list(self.pipelines.keys())