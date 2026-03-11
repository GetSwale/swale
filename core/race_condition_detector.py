#!/usr/bin/env python3
"""
Race Condition Detector for LBYL Patterns

Scans codebase for Look-Before-You-Leap patterns that could cause TOCTOU bugs.

Usage:
    ddev exec "python3 /var/www/html/.opencode/pipelines/src/opencode_pipelines/core/race_condition_detector.py --report /workspace/tmp/race_report.md"
"""

import argparse
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Generator


@dataclass(frozen=False)
class LBYLPattern:
    """Represents a detected Look-Before-You-Leap pattern."""
    
    file_path: str
    line_number: int
    pattern_type: str  # exists_check_before_io, exists_check_before_create, etc.
    code_snippet: str
    description: str


@dataclass(frozen=False)
class DetectionResult:
    """Results from race condition detection."""
    
    total_files_scanned: int = 0
    total_patterns_found: int = 0
    patterns: list[LBYLPattern] = field(default_factory=list)
    
    @property
    def has_violations(self) -> bool:
        return self.total_patterns_found > 0


class RaceConditionDetector:
    """Detects LBYL patterns that could cause TOCTOU race conditions."""
    
    # Patterns to detect - each tuple is (regex, pattern_type, description)
    PATTERNS = [
        (
            r'if\s+not\s+(\w+)\.exists\(\):',
            'negative_exists_check',
            'Negative existence check before operation - vulnerable to TOCTOU'
        ),
        (
            r'if\s+(\w+)\.exists\(\):',
            'positive_exists_check',
            'Positive existence check before operation - consider using exist_ok=True'
        ),
        (
            r'if\s+not\s+(\w+)\.is_dir\(\):',
            'negative_isdir_check',
            'Negative is_dir() check before directory operation - vulnerable to TOCTOU'
        ),
        (
            r'if\s+not\s+(\w+)\.is_file\(\):',
            'negative_isfile_check',
            'Negative is_file() check before file operation - vulnerable to TOCTOU'
        ),
    ]
    
    # Operations that should use atomic patterns instead of existence checks
    IO_OPERATIONS = [
        r'read_text\s*\(',
        r'read_bytes\s*\(',
        r'write_text\s*\(',
        r'write_bytes\s*\(',
        r'mkdir\s*\(',
        r'unlink\s*\(',
        r'rmdir\s*\(',
    ]
    
    def __init__(self, project_root: str = "/var/www/html") -> None:
        self.project_root = Path(project_root)
        self.pipelines_dir = (
            self.project_root / ".opencode/pipelines/src/opencode_pipelines"
        )
    
    def scan_file(self, file_path: Path) -> list[LBYLPattern]:
        """Scan a single file for LBYL patterns."""
        patterns_found: list[LBYLPattern] = []
        
        try:
            content = file_path.read_text(encoding='utf-8')
            lines = content.split('\n')
        except (OSError, UnicodeDecodeError):
            return patterns_found
        
        for i, line in enumerate(lines, start=1):
            # Check each pattern type
            for regex, pattern_type, description in self.PATTERNS:
                if re.search(regex, line):
                    # Look ahead for IO operations within next 5 lines
                    lookahead_start = max(0, i - 3)
                    lookahead_end = min(len(lines), i + 6)
                    context = '\n'.join(lines[lookahead_start:lookahead_end])
                    
                    has_io_operation = any(
                        re.search(io_op, context) for io_op in self.IO_OPERATIONS
                    )
                    
                    if has_io_operation:
                        patterns_found.append(LBYLPattern(
                            file_path=str(file_path.relative_to(self.project_root)),
                            line_number=i,
                            pattern_type=pattern_type,
                            code_snippet=line.strip(),
                            description=description
                        ))
        
        return patterns_found
    
    def scan_directory(self) -> DetectionResult:
        """Scan all Python files in the pipelines directory."""
        result = DetectionResult()
        
        for py_file in self.pipelines_dir.rglob('*.py'):
            # Skip test files and validation scripts themselves
            if 'tests' in str(py_file):
                continue
            if 'race_condition_detector.py' in str(py_file):
                continue
            
            result.total_files_scanned += 1
            patterns = self.scan_file(py_file)
            result.patterns.extend(patterns)
        
        result.total_patterns_found = len(result.patterns)
        return result
    
    def generate_report(self, result: DetectionResult) -> str:
        """Generate a markdown report of detected patterns."""
        lines = [
            "# Race Condition Detector Report",
            "",
            f"**Files Scanned:** {result.total_files_scanned}",
            f"**Patterns Found:** {result.total_patterns_found}",
            "" if result.total_patterns_found == 0 else "**Status: VIOLATIONS DETECTED**\n" + "=" * 60 + "\n",
        ]
        
        if result.patterns:
            # Group by file
            by_file: dict[str, list[LBYLPattern]] = {}
            for pattern in result.patterns:
                if pattern.file_path not in by_file:
                    by_file[pattern.file_path] = []
                by_file[pattern.file_path].append(pattern)
            
            for file_path, patterns in sorted(by_file.items()):
                lines.extend([
                    f"## {file_path}",
                    "",
                    "| Line | Pattern Type | Description |",
                    "|------|--------------|-------------|",
                ])
                
                for pattern in patterns:
                    lines.append(
                        f"| {pattern.line_number} | {pattern.pattern_type} | {pattern.description} |"
                    )
                    
                    # Show code snippet
                    lines.extend([
                        "",
                        "```python",
                        pattern.code_snippet,
                        "```",
                        ""
                    ])
        else:
            lines.append("✅ No LBYL patterns detected. Code follows race-safe EAFY patterns.")
        
        lines.extend([
            "",
            "---",
            "",
            "**Recommendations:**",
            "",
            "1. Replace existence checks with try-except FileNotFoundError patterns",
            "2. Use `mkdir(parents=True, exist_ok=True)` for directory creation",
            "3. Use `unlink(missing_ok=True)` for file deletion",
            "4. Never check `.exists()` before IO operations - use EAFY pattern instead"
        ])
        
        return '\n'.join(lines)


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Detect Look-Before-You-Leap patterns that could cause TOCTOU bugs'
    )
    parser.add_argument(
        '--report', '-r',
        type=str,
        default=None,
        help='Path to write markdown report (optional)'
    )
    
    args = parser.parse_args()
    
    detector = RaceConditionDetector()
    result = detector.scan_directory()
    
    # Print summary to stdout
    print(f"Scanned {result.total_files_scanned} files")
    print(f"Found {result.total_patterns_found} LBYL patterns")
    
    if args.report:
        # Use /tmp for reports since /workspace may not be accessible in DDEV
        import tempfile
        report_path = Path(tempfile.gettempdir()) / f"race_report_{os.getpid()}.md"
        
        try:
            report_content = detector.generate_report(result)
            report_path.write_text(report_content, encoding='utf-8')
            print(f"\nReport written to: {report_path}")
        except OSError as e:
            print(f"\nWarning: Could not write report to file ({e}), showing summary below:")


if __name__ == "__main__":
    main()