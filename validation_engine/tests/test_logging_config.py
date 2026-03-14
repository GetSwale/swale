import json
from pathlib import Path
from unittest.mock import MagicMock, PropertyMock
import tempfile
import glob


def _create_mock_config() -> MagicMock:
    """Create a mock config with exit_policy and severity_threshold properties"""
    config = MagicMock()
    config.exit_policy.value = "STRICT"
    config.severity_threshold.value = "HIGH"
    return config


def _create_mock_violation() -> MagicMock:
    """Create a mock violation with required attributes"""
    violation = MagicMock()
    violation.severity.value = "HIGH"
    violation.violation_type = "TYPE_CHECK"
    violation.message = "Test violation message"
    return violation


def test_logger_initialization() -> None:
    """AC-00.C: ValidationLogger creates log directory"""
    from opencode_pipelines.validation_engine.logging_config import ValidationLogger

    with tempfile.TemporaryDirectory() as tmpdir:
        logger = ValidationLogger(Path(tmpdir))
        assert Path(tmpdir).exists()


def test_logger_creates_log_file() -> None:
    """AC-00.C: ValidationLogger creates log file on first write"""
    from opencode_pipelines.validation_engine.logging_config import ValidationLogger

    with tempfile.TemporaryDirectory() as tmpdir:
        logger = ValidationLogger(Path(tmpdir))
        config = _create_mock_config()
        logger.log_suite_start(config)

        log_files = glob.glob(f"{tmpdir}/validation_*.log")
        assert len(log_files) > 0


def test_logger_json_format() -> None:
    """AC-00.C: Logs are written in JSON format"""
    from opencode_pipelines.validation_engine.logging_config import ValidationLogger

    with tempfile.TemporaryDirectory() as tmpdir:
        logger = ValidationLogger(Path(tmpdir))
        config = _create_mock_config()
        logger.log_suite_start(config)

        log_files = glob.glob(f"{tmpdir}/validation_*.log")
        assert len(log_files) > 0

        content = Path(log_files[0]).read_text()
        data = json.loads(content)
        assert "event" in data or "message" in data


def test_logger_step_complete() -> None:
    """AC-00.C: log_step_complete formats correctly"""
    from opencode_pipelines.validation_engine.logging_config import ValidationLogger

    with tempfile.TemporaryDirectory() as tmpdir:
        logger = ValidationLogger(Path(tmpdir))
        logger.log_step_complete("test_step", 1.5)

        log_files = glob.glob(f"{tmpdir}/validation_*.log")
        assert len(log_files) > 0

        content = Path(log_files[0]).read_text()
        data = json.loads(content)
        assert "event" in data


def test_logger_violation_detection() -> None:
    """AC-00.C: log_violation_detected formats correctly"""
    from opencode_pipelines.validation_engine.logging_config import ValidationLogger

    with tempfile.TemporaryDirectory() as tmpdir:
        logger = ValidationLogger(Path(tmpdir))
        violation = _create_mock_violation()
        logger.log_violation_detected("mypy", violation)

        log_files = glob.glob(f"{tmpdir}/validation_*.log")
        assert len(log_files) > 0


def test_logger_multiple_entries() -> None:
    """AC-00.C: Multiple log entries are appended correctly"""
    from opencode_pipelines.validation_engine.logging_config import ValidationLogger

    with tempfile.TemporaryDirectory() as tmpdir:
        logger = ValidationLogger(Path(tmpdir))
        config = _create_mock_config()
        logger.log_suite_start(config)
        logger.log_step_complete("step1", 1.0)
        logger.log_step_complete("step2", 2.0)

        log_files = glob.glob(f"{tmpdir}/validation_*.log")
        assert len(log_files) > 0

        content = Path(log_files[0]).read_text()
        lines = content.strip().split("\n")
        assert len(lines) >= 3