#!/usr/bin/env python3
"""Markdown Spec Auditor - Audits .md specification files with joint detection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from opencode_pipelines.validation_engine.audit.core_scanner import CoreModuleScanner
from opencode_pipelines.validation_engine.audit.violation_detectors import (
    ImportErrorDetector,
    EnhancedProtocolViolationDetector as ProtocolViolationDetector,
    ContextAttributeDetector,
    PatternReinventionDetector,
    SRPDetector,
    SimilarityMatchDetector,
)
from opencode_pipelines.validation_engine.audit.spec_parser import MarkdownSpecParser


class MarkdownSpecAuditor:
    """Auditor for markdown specification files using shared detector infrastructure."""

    def __init__(self, core_module_path: str | Path):
        self.core_module_path = Path(core_module_path)
        self.scanner = CoreModuleScanner(self.core_module_path)
        self.scanner.scan()  # Actually scan the module
        
        self.detectors: list[Any] = [
            ImportErrorDetector(self.scanner),
            SimilarityMatchDetector(self.scanner),
            ProtocolViolationDetector(self.scanner),
            ContextAttributeDetector(self.scanner),
            PatternReinventionDetector(),
            SRPDetector(self.scanner, method_threshold=5),
        ]

    def audit_markdown(self, markdown_path: str | Path) -> list[Any]:  # type: ignore[type-arg]
        """Audit a markdown specification file for compliance violations.
        
        Args:
            markdown_path: Path to the .md specification file to audit.
            
        Returns:
            List of Violation objects for detected issues.
        """
        from opencode_pipelines.validation_engine.audit.violations import Violation
        
        violations: list[Violation] = []
        
        md_parser = MarkdownSpecParser()
        extraction = md_parser.parse(Path(markdown_path))
        
        for detector in self.detectors:
            detector_violations = detector.detect(extraction)
            violations.extend(detector_violations)
        
        return violations

    def audit_directory(self, directory_path: str | Path) -> list[Any]:  # type: ignore[type-arg]
        """Audit all .md files in a directory for compliance violations.
        
        Args:
            directory_path: Path to the directory containing .md files.
            
        Returns:
            List of Violation objects for all detected issues across files.
        """
        from opencode_pipelines.validation_engine.audit.violations import Violation
        
        violations: list[Violation] = []
        md_files = list(Path(directory_path).rglob("*.md"))
        
        for md_file in md_files:
            file_violations = self.audit_markdown(md_file)
            violations.extend(file_violations)
        
        return violations

    def get_supported_extensions(self) -> list[str]:
        """Return supported file extensions."""
        return [".md"]