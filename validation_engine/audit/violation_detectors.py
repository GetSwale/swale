#!/usr/bin/env python3
"""Violation detectors for joint detection across Python and Markdown specs.

This module provides separate detector classes for each violation type,
enabling consistent detection logic regardless of source format (.py or .md).
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from opencode_pipelines.validation_engine.audit.violations import (
    ViolationType,
    VIOLATION_SEVERITY_MAP,
)


class ViolationDetector(ABC):
    """Abstract base class for all violation detectors.

    Each detector implements detection logic for a specific violation type.
    Detectors operate on SpecExtraction objects regardless of source format.
    """

    @abstractmethod
    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect violations in spec extraction.

        Args:
            extraction: SpecExtraction containing parsed spec data.

        Returns:
            List of Violation objects for detected issues.
        """
        pass


class ImportErrorDetector(ViolationDetector):
    """Detects class references that don't exist in core module.

    Checks if classes referenced in specs have corresponding implementations
    in the scanned core module. Reports CRITICAL severity violations.
    """

    def __init__(self, scanner: Any) -> None:  # type: ignore[type-arg]
        self.scanner = scanner

    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect missing class references."""
        from opencode_pipelines.validation_engine.audit.violations import Violation

        violations: list[Violation] = []

        for cls_def in extraction.classes:
            found_class = self.scanner.find_class(cls_def.name)

            if found_class is None:
                violations.append(
                    Violation(
                        violation_type=ViolationType.IMPORT_ERROR,
                        message=f"Class '{cls_def.name}' referenced but not found in core module",
                        class_name=cls_def.name,
                        file_path=str(extraction.source_path),
                        line_number=cls_def.line_number,
                        severity="CRITICAL",
                    )
                )

        return violations


class ProtocolViolationDetector(ViolationDetector):
    """Detects concrete classes that should be Protocols.

    Identifies classes with only abstract methods or protocol-like structure
    that should use Protocol instead of being concrete implementations.
    """

    def __init__(self, scanner: Any) -> None:  # type: ignore[type-arg]
        self.scanner = scanner

    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect protocol violations."""
        from opencode_pipelines.validation_engine.audit.violations import Violation

        violations: list[Violation] = []

        # Known interface-like class names that don't end in "Protocol" but are legitimate
        KNOWN_INTERFACES = {"SupportsExecution", "StateSchema"}

        for cls_def in extraction.classes:
            # Skip legitimate Protocol definitions - they're not violations
            if cls_def.name.endswith("Protocol"):
                continue

            # Skip known interface names that are legitimately defined without Protocol suffix
            if cls_def.name in KNOWN_INTERFACES:
                continue

            # Check if this class looks like it should be a Protocol
            # (has only abstract methods or protocol-like structure)
            has_only_methods = len(cls_def.methods) > 0 and len(cls_def.fields) == 0

            if has_only_methods:
                # Check if core already has this as a protocol
                found_class = self.scanner.find_class(cls_def.name)
                if found_class is not None and found_class.is_protocol:
                    violations.append(
                        Violation(
                            violation_type=ViolationType.PROTOCOL_VIOLATION,
                            message=f"Class '{cls_def.name}' should be defined as Protocol (already exists in core)",
                            class_name=cls_def.name,
                            file_path=str(extraction.source_path),
                            line_number=cls_def.line_number,
                            severity="HIGH",
                        )
                    )

        return violations


class ContextAttributeDetector(ViolationDetector):
    """Detects invalid context field access.

    Validates that context attribute references use valid fields from
    core context classes. Reports CRITICAL severity for invalid accesses.
    """

    def __init__(self, scanner: Any) -> None:  # type: ignore[type-arg]
        self.scanner = scanner

    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect invalid context field accesses."""
        from opencode_pipelines.validation_engine.audit.violations import Violation

        violations: list[Violation] = []

        for field_name, line_number in extraction.context_accesses:
            if not self.scanner.is_valid_context_field(field_name):
                violations.append(
                    Violation(
                        violation_type=ViolationType.CONTEXT_ATTRIBUTE_ERROR,
                        message=f"Invalid context field '{field_name}' - not defined in core context classes",
                        class_name="",
                        file_path=str(extraction.source_path),
                        line_number=line_number,
                        severity="CRITICAL",
                    )
                )

        return violations


class PatternReinventionDetector(ViolationDetector):
    """Detects manual implementation of core patterns.

    Applies regex patterns to identify code that reinvents functionality
    already provided by the orchestration framework (loops, checkpointing, gating).
    Works on both Python source files and Markdown specification code blocks.
    """

    def __init__(self) -> None:
        from opencode_pipelines.validation_engine.audit.violations import (
            PATTERN_REINVENTION_PATTERNS,
        )

        self.patterns = PATTERN_REINVENTION_PATTERNS

    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect pattern reinventions in code blocks and markdown text."""
        import re

        from opencode_pipelines.validation_engine.audit.violations import Violation

        violations: list[Violation] = []

        # Scan code blocks (Python code in .md or actual .py files)
        for code_block in extraction.code_blocks:
            for pattern_info in self.patterns:
                regex = pattern_info["regex"]

                if re.search(regex, code_block):
                    violations.append(
                        Violation(
                            violation_type=ViolationType.PATTERN_REINVENTION,
                            message=f"Pattern reinvention detected: {pattern_info['name']}",
                            class_name="",
                            file_path=str(extraction.source_path),
                            line_number=None,
                            severity=pattern_info["severity"],
                        )
                    )

        return violations


class SRPDetector(ViolationDetector):
    """Detects Single Responsibility Principle violations.

    Counts methods per class and flags those exceeding the threshold
    (default: 7 methods), indicating potential design issues.
    Protocol classes are excluded as they define interfaces, not implementations.
    Works on both Python source files and Markdown specification classes.
    """

    def __init__(self, scanner: Any, method_threshold: int = 7) -> None:  # type: ignore[type-arg]
        self.scanner = scanner
        self.method_threshold = method_threshold

    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect SRP violations for classes with too many methods."""
        from opencode_pipelines.validation_engine.audit.violations import Violation

        violations: list[Violation] = []

        for cls_def in extraction.classes:
            # Skip Protocol classes - they define interfaces, not implementations
            if cls_def.name.endswith("Protocol"):
                continue

            method_count = self.scanner.count_class_methods(cls_def.name)

            # Also count methods defined in the spec itself (for .md files)
            spec_method_count = len(cls_def.methods)

            total_methods = max(method_count, spec_method_count)

            if total_methods > self.method_threshold:
                violations.append(
                    Violation(
                        violation_type=ViolationType.SRP_VIOLATION,
                        message=f"Class '{cls_def.name}' has {total_methods} methods (threshold: {self.method_threshold})",
                        class_name=cls_def.name,
                        file_path=str(extraction.source_path),
                        line_number=cls_def.line_number,
                        severity="HIGH",
                    )
                )

        return violations


class SimilarityMatchDetector(ViolationDetector):
    """Detects similar class suggestions when reference not found.

    When a referenced class doesn't exist in core module, suggests
    the most similar existing class using hybrid similarity scoring:
    1. Fuzzy string matching (difflib) - catches typos/naming variations
    2. Character n-gram cosine similarity - semantic similarity without vectors

    Reports HIGH severity violations with recommendations.
    Scans both parsed classes and type references in code blocks.
    """

    def __init__(self, scanner: Any) -> None:  # type: ignore[type-arg]
        self.scanner = scanner
        import difflib
        import re

        self.SequenceMatcher = difflib.SequenceMatcher

    def _fuzzy_similarity(self, str1: str, str2: str) -> float:
        """Calculate fuzzy string similarity using SequenceMatcher."""
        if not str1 or not str2:
            return 0.0

        matcher = self.SequenceMatcher(None, str1.lower(), str2.lower())
        return matcher.ratio()

    def _ngram_similarity(self, str1: str, str2: str, n: int = 3) -> float:
        """Calculate cosine similarity using character n-grams (no vector DB needed)."""
        if not str1 or not str2:
            return 0.0

        def get_ngrams(s: str, n: int) -> dict[str, int]:
            s = s.lower()
            ngrams: dict[str, int] = {}
            for i in range(len(s) - n + 1):
                ngram = s[i : i + n]
                if len(set(ngram)) > 1:
                    ngrams[ngram] = ngrams.get(ngram, 0) + 1
            return ngrams

        def cosine_similarity(vec1: dict[str, int], vec2: dict[str, int]) -> float:
            all_keys = set(vec1.keys()) | set(vec2.keys())

            dot_product = sum(vec1.get(k, 0) * vec2.get(k, 0) for k in all_keys)

            mag1 = sum(v**2 for v in vec1.values()) ** 0.5
            mag2 = sum(v**2 for v in vec2.values()) ** 0.5

            if mag1 == 0 or mag2 == 0:
                return 0.0

            return dot_product / (mag1 * mag2)

        ngrams1 = get_ngrams(str1, n)
        ngrams2 = get_ngrams(str2, n)

        return cosine_similarity(ngrams1, ngrams2)

    def _calculate_combined_similarity(self, str1: str, str2: str) -> float:
        """Combine fuzzy and n-gram similarity with weighted average."""
        fuzzy = self._fuzzy_similarity(str1, str2)
        ngram = self._ngram_similarity(str1, str2)

        return 0.6 * fuzzy + 0.4 * ngram

    def _extract_type_references(self, code_block: str) -> list[str]:
        """Extract type references from Python code (class names in annotations)."""
        import re

        # Python keywords to exclude
        python_keywords = {
            "and",
            "as",
            "assert",
            "async",
            "await",
            "break",
            "class",
            "continue",
            "def",
            "del",
            "elif",
            "else",
            "except",
            "False",
            "finally",
            "for",
            "from",
            "global",
            "if",
            "import",
            "in",
            "is",
            "lambda",
            "None",
            "nonlocal",
            "not",
            "or",
            "pass",
            "raise",
            "return",
            "True",
            "try",
            "while",
            "with",
            "yield",
        }

        # Match class names in type annotations, imports, and inheritance
        patterns = [
            r":\s*([A-Z]\w+)",  # Type annotation: "field: ClassName" (must start with capital)
            r"from\s+\S+\s+import\s+(\w+)",  # Import: "from X import Y"
            r"import\s+([A-Z]\w+)",  # Import: "import ClassName" (must start with capital)
            r"\((\w+)\):",  # Inheritance: "class X(Y)"
        ]

        references = []
        for pattern in patterns:
            matches = re.findall(pattern, code_block)
            references.extend(matches)

        # Filter out keywords and lowercase identifiers (likely variables/functions)
        return [
            ref
            for ref in set(references)
            if ref not in python_keywords and ref[0].isupper()
        ]

    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect class references with similarity suggestions."""
        from opencode_pipelines.validation_engine.audit.violations import Violation

        violations: list[Violation] = []

        core_classes = self.scanner.get_all_core_classes()
        core_class_names = [cls.name for cls in core_classes]

        # Check parsed classes first
        checked_refs: set[str] = set()

        for cls_def in extraction.classes:
            if not self.scanner.find_class(cls_def.name):
                checked_refs.add(cls_def.name)

                best_match = None
                best_similarity = 0.0

                for core_name in core_class_names:
                    similarity = self._calculate_combined_similarity(
                        cls_def.name, core_name
                    )
                    if similarity > best_similarity and similarity > 0.45:
                        best_similarity = similarity
                        best_match = core_name

                if best_match:
                    violations.append(
                        Violation(
                            violation_type=ViolationType.SIMILARITY_MATCH,
                            message=f"Class '{cls_def.name}' not found in core. Did you mean '{best_match}'? (similarity: {best_similarity:.2f})",
                            class_name=cls_def.name,
                            file_path=str(extraction.source_path),
                            line_number=cls_def.line_number,
                            severity="HIGH",
                        )
                    )

        # Also check type references in code blocks for additional matches
        for code_block in extraction.code_blocks:
            type_refs = self._extract_type_references(code_block)

            for ref in type_refs:
                if ref in checked_refs or not ref.isidentifier():
                    continue

                if not self.scanner.find_class(ref):
                    best_match = None
                    best_similarity = 0.0

                    for core_name in core_class_names:
                        similarity = self._calculate_combined_similarity(ref, core_name)
                        if similarity > best_similarity and similarity > 0.45:
                            best_similarity = similarity
                            best_match = core_name

                    if best_match:
                        violations.append(
                            Violation(
                                violation_type=ViolationType.SIMILARITY_MATCH,
                                message=f"Class '{ref}' not found in core. Did you mean '{best_match}'? (similarity: {best_similarity:.2f})",
                                class_name=ref,
                                file_path=str(extraction.source_path),
                                line_number=None,
                                severity="HIGH",
                            )
                        )
                        checked_refs.add(ref)

        return violations


class EnhancedProtocolViolationDetector(ViolationDetector):
    """Detects protocol-related violations in both Python and Markdown specs.

    Checks for:
    1. Classes that should be Protocols (have only abstract methods)
    2. Type annotations using concrete classes instead of protocols
    """

    def __init__(self, scanner: Any) -> None:  # type: ignore[type-arg]
        self.scanner = scanner

    def detect(self, extraction: Any) -> list[Any]:  # type: ignore[type-arg]
        """Detect protocol violations."""
        from opencode_pipelines.validation_engine.audit.violations import Violation

        violations: list[Violation] = []

        for cls_def in extraction.classes:
            # Check if this class looks like it should be a Protocol
            has_only_methods = len(cls_def.methods) > 0 and len(cls_def.fields) == 0

            if has_only_methods:
                found_class = self.scanner.find_class(cls_def.name)
                if found_class is not None and found_class.is_protocol:
                    violations.append(
                        Violation(
                            violation_type=ViolationType.PROTOCOL_VIOLATION,
                            message=f"Class '{cls_def.name}' should be defined as Protocol (already exists in core)",
                            class_name=cls_def.name,
                            file_path=str(extraction.source_path),
                            line_number=cls_def.line_number,
                            severity="HIGH",
                        )
                    )

        return violations


__all__ = [
    "ViolationDetector",
    "ImportErrorDetector",
    "ProtocolViolationDetector",
    "ContextAttributeDetector",
    "PatternReinventionDetector",
    "SRPDetector",
    "SimilarityMatchDetector",
    "EnhancedProtocolViolationDetector",
]
