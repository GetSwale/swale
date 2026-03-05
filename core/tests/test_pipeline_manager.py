# Test for Pipeline Manager functionality
import os
from typing import Any, Dict, Optional

from opencode_pipelines.core.pipeline_manager import PipelineManager
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration


def test_pipeline_manager() -> None:
    """Test the PipelineManager functionality."""
    manager = PipelineManager()

    # Test registering a pipeline
    assert len(manager.list_pipelines()) == 0

    # Create a mock pipeline class
    class MockPipeline:
        config: Optional[Any]

        def __init__(self, **kwargs: Dict[str, Any]) -> None:
            self.config = kwargs.get('config')

    # Register pipeline
    config = PipelineConfiguration("test", ["step1"], {}, {})  # type: ignore[arg-type]
    manager.register_pipeline("test_pipeline", MockPipeline, config)

    # Test getting pipeline
    pipeline_class = manager.get_pipeline("test_pipeline")
    assert pipeline_class is MockPipeline

    # Test getting configuration
    retrieved_config = manager.get_configuration("test_pipeline")
    assert retrieved_config is config

    # Test creating pipeline
    pipeline_instance = manager.create_pipeline("test_pipeline")
    assert pipeline_instance is not None
    assert pipeline_instance.config == config

    # Test listing pipelines
    pipelines = manager.list_pipelines()
    assert "test_pipeline" in pipelines
    assert len(pipelines) == 1

    # Test non-existent pipeline
    assert manager.get_pipeline("nonexistent") is None
    assert manager.get_configuration("nonexistent") is None

    print("All pipeline manager tests passed!")


