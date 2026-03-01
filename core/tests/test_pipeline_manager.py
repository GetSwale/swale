# Test for Pipeline Manager functionality
import sys
import os

# Add the source directory to the path so we can import our modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from opencode_pipelines.core.pipeline_manager import PipelineManager
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration


def test_pipeline_manager():
    """Test the PipelineManager functionality."""
    manager = PipelineManager()
    
    # Test registering a pipeline
    assert len(manager.list_pipelines()) == 0
    
    # Create a mock pipeline class
    class MockPipeline:
        def __init__(self, **kwargs):
            self.config = kwargs.get('config')
    
    # Register pipeline
    config = PipelineConfiguration("test", ["step1"], {}, {})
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


if __name__ == "__main__":
    test_pipeline_manager()