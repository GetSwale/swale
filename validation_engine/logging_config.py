from datetime import datetime
import json
import logging
from pathlib import Path


class _JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(float(record.created)).isoformat()
        log_data: dict[str, object] = {
            "timestamp": timestamp,
            "level": record.levelname,
            "message": record.getMessage(),
            "module": record.name,
        }

        if hasattr(record, "msg_dict"):
            msg_dict = getattr(record, "msg_dict", {})
            log_data.update(msg_dict)

        return json.dumps(log_data)


class ValidationLogger:
    """Structured logging for validation suite"""

    def __init__(self, log_dir: Path) -> None:
        self.log_dir = log_dir
        self._setup_logger()

    def _setup_logger(self) -> None:
        """Initialize logger with JSON formatter and file handler"""
        self.log_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d")
        log_file = self.log_dir / f"validation_{timestamp}.log"

        self.logger = logging.getLogger("validation_suite")
        self.logger.setLevel(logging.INFO)

        file_handler = logging.FileHandler(log_file)
        formatter = _JSONFormatter()
        file_handler.setFormatter(formatter)

        self.logger.addHandler(file_handler)

    def log_suite_start(self, config: object) -> None:
        """Log suite start event with configuration"""
        exit_policy = "UNKNOWN"
        severity_threshold = "UNKNOWN"

        if hasattr(config, "exit_policy") and hasattr(config.exit_policy, "value"):
            exit_policy = config.exit_policy.value

        if hasattr(config, "severity_threshold") and hasattr(
            config.severity_threshold, "value"
        ):
            severity_threshold = config.severity_threshold.value

        log_record = logging.LogRecord(
            name="validation_suite",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="",
            args=(),
            exc_info=None,
        )
        log_record.msg_dict = {
            "event": "suite_started",
            "config": {
                "exit_policy": exit_policy,
                "severity_threshold": severity_threshold,
            },
        }
        self.logger.handle(log_record)

    def log_step_complete(self, step_name: str, duration_seconds: float) -> None:
        """Log completed step with duration"""
        log_record = logging.LogRecord(
            name="validation_suite",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="",
            args=(),
            exc_info=None,
        )
        log_record.msg_dict = {
            "event": "step_completed",
            "step": step_name,
            "duration_seconds": duration_seconds,
        }
        self.logger.handle(log_record)

    def log_violation_detected(self, validator: str, violation: object) -> None:
        """Log detected violation with details"""
        severity = "UNKNOWN"
        violation_type = "UNKNOWN"
        message = ""

        if hasattr(violation, "severity") and hasattr(violation.severity, "value"):
            severity = violation.severity.value

        if hasattr(violation, "violation_type"):
            violation_type = violation.violation_type

        if hasattr(violation, "message"):
            message = violation.message

        log_record = logging.LogRecord(
            name="validation_suite",
            level=logging.WARNING,
            pathname="",
            lineno=0,
            msg="",
            args=(),
            exc_info=None,
        )
        log_record.msg_dict = {
            "event": "violation_detected",
            "validator": validator,
            "severity": severity,
            "type": violation_type,
            "message": message,
        }
        self.logger.handle(log_record)
