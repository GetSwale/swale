# Test for QA Pipeline functionality
import pytest
from unittest.mock import Mock
from opencode_pipelines.qa.pipeline import QAPipeline
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration


def test_qa_pipeline_creation():
    """Test that QAPipeline can be created successfully."""
    pipeline = QAPipeline()
    assert pipeline is not None
    assert isinstance(pipeline, QAPipeline)


def test_qa_pipeline_registry():
    """Test that QAPipeline has proper registry functionality."""
    pipeline = QAPipeline()
    assert isinstance(pipeline.registry, PipelineRegistry)


def test_qa_pipeline_configuration():
    """Test that QAPipeline handles configuration properly."""
    config = PipelineConfiguration("qa", ["step1", "step2"], {}, {})
    pipeline = QAPipeline(config=config)
    assert pipeline.config == config


def test_qa_pipeline_step_sequence():
    """Test that QAPipeline has proper step sequence."""
    pipeline = QAPipeline()
    sequence = pipeline.get_step_sequence()
    assert isinstance(sequence, list)
    assert len(sequence) > 0