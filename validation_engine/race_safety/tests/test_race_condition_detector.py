"""Tests for RaceConditionDetector."""

import pytest
from pathlib import Path
from opencode_pipelines.validation_engine.race_safety.race_condition_detector import (
    RaceConditionDetector,
    LBYLPattern,
    DetectionResult,
)


class TestLBYLPattern:
    """Test LBYLPattern dataclass."""

    def test_pattern_creation(self) -> None:
        pattern = LBYLPattern(
            file_path="test.py",
            line_number=10,
            pattern_type="negative_exists_check",
            code_snippet="if not path.exists():",
            description="Negative existence check before operation - vulnerable to TOCTOU"
        )
        
        assert pattern.file_path == "test.py"
        assert pattern.line_number == 10
        assert pattern.pattern_type == "negative_exists_check"


class TestDetectionResult:
    """Test DetectionResult dataclass."""

    def test_empty_result(self) -> None:
        result = DetectionResult()
        
        assert result.total_files_scanned == 0
        assert result.total_patterns_found == 0
        assert len(result.patterns) == 0
        assert not result.has_violations

    def test_result_with_violations(self) -> None:
        pattern = LBYLPattern(
            file_path="test.py",
            line_number=10,
            pattern_type="negative_exists_check",
            code_snippet="",
            description=""
        )
        
        result = DetectionResult(total_files_scanned=5, total_patterns_found=1)
        result.patterns.append(pattern)
        
        assert result.total_files_scanned == 5
        assert result.total_patterns_found == 1
        assert len(result.patterns) == 1
        assert result.has_violations


class TestRaceConditionDetector:
    """Test RaceConditionDetector class."""

    def test_detector_initialization(self, tmp_path: Path) -> None:
        # Create a minimal pipelines directory structure for testing
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        
        assert detector.project_root == tmp_path
        assert detector.pipelines_dir == test_pipelines_dir

    def test_scan_file_no_patterns(self, tmp_path: Path) -> None:
        """Test scanning a file with no LBYL patterns."""
        safe_code = '''
from pathlib import Path

def read_file(path: Path) -> str:
    try:
        return path.read_text()
    except FileNotFoundError:
        return ""
'''
        
        test_file = tmp_path / "safe.py"
        test_file.write_text(safe_code)
        
        # Create minimal pipelines dir for detector initialization
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        patterns = detector.scan_file(test_file)
        
        assert len(patterns) == 0

    def test_scan_file_negative_exists_check(self, tmp_path: Path) -> None:
        """Test detecting negative exists check pattern."""
        unsafe_code = '''
from pathlib import Path

def read_file(path: Path) -> str | None:
    if not path.exists():
        return None
    return path.read_text()
'''
        
        test_file = tmp_path / "unsafe.py"
        test_file.write_text(unsafe_code)
        
        # Create minimal pipelines dir for detector initialization
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        patterns = detector.scan_file(test_file)
        
        assert len(patterns) == 1
        assert patterns[0].pattern_type == "negative_exists_check"

    def test_scan_file_positive_exists_check(self, tmp_path: Path) -> None:
        """Test detecting positive exists check pattern."""
        unsafe_code = '''
from pathlib import Path

def read_file(path: Path) -> str | None:
    if path.exists():
        return path.read_text()
    return None
'''
        
        test_file = tmp_path / "unsafe.py"
        test_file.write_text(unsafe_code)
        
        # Create minimal pipelines dir for detector initialization
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        patterns = detector.scan_file(test_file)
        
        assert len(patterns) == 1
        assert patterns[0].pattern_type == "positive_exists_check"

    def test_scan_directory(self, tmp_path: Path) -> None:
        """Test scanning entire directory."""
        # Create minimal pipelines dir for detector initialization
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        # Create safe file inside pipelines dir
        safe_code = '''
def safe_function():
    pass
'''
        
        # Create unsafe file inside pipelines dir
        unsafe_code = '''
from pathlib import Path

def unsafe_function(path: Path):
    if path.exists():
        return path.read_text()
'''
        
        (test_pipelines_dir / "safe.py").write_text(safe_code)
        (test_pipelines_dir / "unsafe.py").write_text(unsafe_code)
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        result = detector.scan_directory()
        
        assert result.total_files_scanned == 2
        assert result.total_patterns_found >= 1

    def test_scan_file_with_isdir_check(self, tmp_path: Path) -> None:
        """Test detecting is_dir check pattern."""
        unsafe_code = '''
from pathlib import Path

def ensure_dir(path: Path):
    if not path.is_dir():
        path.mkdir(parents=True)
'''
        
        test_file = tmp_path / "unsafe.py"
        test_file.write_text(unsafe_code)
        
        # Create minimal pipelines dir for detector initialization
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        patterns = detector.scan_file(test_file)
        
        assert len(patterns) == 1
        assert patterns[0].pattern_type == "negative_isdir_check"

    def test_skip_test_files(self, tmp_path: Path) -> None:
        """Test that test files are skipped during directory scan."""
        unsafe_code = '''
from pathlib import Path

def test_function(path: Path):
    if path.exists():
        return path.read_text()
'''
        
        # Create minimal pipelines dir for detector initialization
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        # Create file in tests subdirectory (should be skipped)
        tests_dir = test_pipelines_dir / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_unsafe.py").write_text(unsafe_code)
        
        # Create safe file inside pipelines dir but outside tests
        (test_pipelines_dir / "safe.py").write_text("def safe(): pass")
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        result = detector.scan_directory()
        
        assert result.total_files_scanned == 1
        assert result.total_patterns_found == 0

    def test_report_generation_empty(self) -> None:
        """Test report generation with no violations."""
        detector = RaceConditionDetector()
        result = DetectionResult(total_files_scanned=5, total_patterns_found=0)
        
        report = detector.generate_report(result)
        
        assert "No LBYL patterns detected" in report
        assert "**Status: VIOLATIONS DETECTED**" not in report

    def test_report_generation_with_violations(self) -> None:
        """Test report generation with violations."""
        pattern = LBYLPattern(
            file_path="test.py",
            line_number=10,
            pattern_type="negative_exists_check",
            code_snippet="if not path.exists():",
            description="Negative existence check before operation"
        )
        
        detector = RaceConditionDetector()
        result = DetectionResult(
            total_files_scanned=5, 
            total_patterns_found=1,
            patterns=[pattern]
        )
        
        report = detector.generate_report(result)
        
        assert "test.py" in report
        assert "Line 10" in report or "| 10 |" in report
        assert "**Status: VIOLATIONS DETECTED**" in report

    def test_scan_file_unicode_decode_error(self, tmp_path: Path) -> None:
        """Test handling of files with encoding errors."""
        # Create a file with invalid UTF-8 sequence
        unsafe_code = b'\xff\xfeif not path.exists():\n    return path.read_text()'
        
        test_file = tmp_path / "unsafe.py"
        test_file.write_bytes(unsafe_code)
        
        # Create minimal pipelines dir for detector initialization
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        patterns = detector.scan_file(test_file)
        
        # Should handle gracefully and return empty list
        assert len(patterns) == 0

    def test_scan_file_relative_path_error(self, tmp_path: Path) -> None:
        """Test handling when file is outside project root."""
        unsafe_code = '''
from pathlib import Path

def read_file(path: Path):
    if not path.exists():
        return path.read_text()
'''
        
        # Create test file in different location than pipelines dir
        external_dir = tmp_path / "external"
        external_dir.mkdir()
        test_file = external_dir / "unsafe.py"
        test_file.write_text(unsafe_code)
        
        # Pipelines dir is separate from test file location
        test_pipelines_dir = tmp_path / "opencode_pipelines"
        test_pipelines_dir.mkdir()
        
        detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
        patterns = detector.scan_file(test_file)
        
        assert len(patterns) == 1

    def test_generate_report_multiple_files(self) -> None:
        """Test report generation with violations across multiple files."""
        pattern1 = LBYLPattern(
            file_path="file1.py",
            line_number=5,
            pattern_type="negative_exists_check",
            code_snippet="if not path.exists():",
            description="Negative check"
        )
        
        pattern2 = LBYLPattern(
            file_path="file2.py",
            line_number=10,
            pattern_type="positive_exists_check",
            code_snippet="if path.exists():",
            description="Positive check"
        )
        
        detector = RaceConditionDetector()
        result = DetectionResult(
            total_files_scanned=3, 
            total_patterns_found=2,
            patterns=[pattern1, pattern2]
        )
        
        report = detector.generate_report(result)
        
        assert "file1.py" in report
        assert "file2.py" in report
        assert "| 5 |" in report
        assert "| 10 |" in report