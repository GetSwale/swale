#!/usr/bin/env python3
"""Core module scanner - extracts class definitions from Python AST."""

import ast
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FileInfo:
    """Information about a Python file."""

    path: str
    line_count: int
    class_count: int
    has_exports: bool = False


@dataclass
class CoreClassInfo:
    """Information about a class found in core module.

    API RESILIENCE: This structure is generic and does not reference any specific
    class names. It captures all class metadata dynamically from AST parsing.
    """

    name: str
    file_path: str
    line_number: int
    generic_params: list[str] = field(default_factory=list)
    inherits_from: str | None = None
    purpose: str = ""
    key_methods: list[str] = field(default_factory=list)
    method_signatures: dict[str, str] = field(
        default_factory=dict
    )  # method_name -> signature
    fields: dict[str, str] = field(default_factory=dict)  # field_name -> type
    is_protocol: bool = False  # Is this a Protocol class?


class CoreModuleScanner:
    """Scans the core module and builds a complete class inventory with semantic understanding.

    API RESILIENCE GUARANTEE: This scanner contains NO hardcoded class names or
    dictionary-based mappings for concrete implementations. All protocol and
    context detection is performed dynamically via AST scanning of the core module.
    """

    def __init__(self, core_module_path: Path) -> None:
        # Convert /workspace paths to /var/www/html for DDEV container execution
        path_str = str(core_module_path)
        if path_str.startswith("/workspace/"):
            path_str = path_str.replace("/workspace/", "/var/www/html/", 1)

        self.core_module_path = Path(path_str)
        self.classes: list[CoreClassInfo] = []
        self.files: dict[str, FileInfo] = {}
        self.exports: dict[str, str] = {}

        # Build semantic index AFTER all classes are loaded
        self._semantic_index: dict[str, list[tuple[str, float]]] = {}

    def scan(self) -> None:
        """Scan all Python files in the core module."""
        for py_file in self.core_module_path.rglob("*.py"):
            if "__pycache__" in str(py_file):
                continue

            file_info = self._scan_file(py_file)
            if file_info:
                self.files[file_info.path] = file_info
            self._scan_exports(py_file)

        # Build semantic index AFTER all classes are loaded
        self._build_semantic_index()

    def _extract_keywords(self, text: str) -> set[str]:
        """Extract meaningful keywords from text (docstrings, method names)."""
        if not text:
            return set()

        words = __import__("re").findall(r"\b[a-z]{3,}\b", text.lower())

        stop_words = {
            "the",
            "and",
            "for",
            "are",
            "but",
            "not",
            "you",
            "all",
            "can",
            "had",
            "her",
            "was",
            "one",
            "our",
            "out",
            "has",
            "have",
            "been",
            "were",
            "say",
            "this",
            "that",
            "with",
            "from",
            "they",
            "into",
            "each",
            "when",
            "then",
            "class",
            "method",
            "function",
            "property",
            "attribute",
            "type",
            "data",
        }

        keywords = [w for w in words if w not in stop_words]

        return set(keywords)

    def _build_semantic_index(self) -> None:
        """Build a semantic index mapping keywords to classes with relevance scores."""

        keyword_to_classes: dict[str, list[tuple[str, float]]] = {}

        for cls in self.classes:
            text_parts = [cls.purpose.lower(), cls.name.lower()]

            if cls.key_methods:
                methods_text = " ".join(cls.key_methods).lower()
                text_parts.append(methods_text)

            full_text = " ".join(text_parts)
            keywords = self._extract_keywords(full_text)

            for kw in keywords:
                if kw not in keyword_to_classes:
                    keyword_to_classes[kw] = []

                relevance: float = 0.5
                if cls.purpose and kw in cls.purpose.lower():
                    relevance += 0.3
                if any(kw in method for method in cls.key_methods):
                    relevance += 0.2

                keyword_to_classes[kw].append((cls.name, relevance))

        self._semantic_index = {
            kw: sorted(classes, key=lambda x: x[1], reverse=True)
            for kw, classes in keyword_to_classes.items()
        }

    def _get_inheritance_chain(self, class_name: str) -> list[str]:
        """Get full inheritance chain for a class."""
        chain = [class_name]
        cls_info = next((c for c in self.classes if c.name == class_name), None)

        while cls_info and cls_info.inherits_from:
            parent = cls_info.inherits_from
            chain.append(parent)
            cls_info = next((c for c in self.classes if c.name == parent), None)

        return chain

    def _semantic_similarity_match(
        self, target_name: str, threshold: float = 0.5
    ) -> list[tuple[str, float]]:
        """Find classes with similar semantic purpose using keyword matching."""
        import difflib

        matches: list[tuple[str, float]] = []
        target_lower = target_name.lower()

        # Extract keywords from target name
        target_keywords = self._extract_keywords(target_lower)

        # Find classes that share significant keywords
        for kw in target_keywords:
            if kw in self._semantic_index:
                for cls_name, relevance in self._semantic_index[kw]:
                    # Also check name similarity as secondary factor
                    name_ratio = difflib.SequenceMatcher(
                        None, target_lower, cls_name.lower()
                    ).ratio()

                    # Combined score: keyword match + name similarity
                    combined_score: float = (relevance * 0.6) + (name_ratio * 0.4)

                    if combined_score >= threshold and not any(
                        m[0] == cls_name for m in matches
                    ):
                        matches.append((cls_name, combined_score))

        return sorted(matches, key=lambda x: x[1], reverse=True)

    def _find_similar_by_inheritance(
        self, target_name: str, threshold: float = 0.5
    ) -> list[tuple[str, float]]:
        """Find classes that share inheritance patterns or are in same hierarchy."""
        import difflib

        matches: list[tuple[str, float]] = []

        # Check if target might be a variant of existing class (e.g., "LoopSubtasks" vs "LoopSequence")
        for cls in self.classes:
            # Extract base type from name (e.g., "Loop" from "LoopSubtasks", "LoopSequence")
            cls_base = __import__("re").match(r"^([A-Za-z]+)", cls.name)
            target_base = __import__("re").match(r"^([A-Za-z]+)", target_name)

            if cls_base and target_base:
                base_match_ratio = difflib.SequenceMatcher(
                    None, cls_base.group(1).lower(), target_base.group(1).lower()
                ).ratio()

                # If bases match significantly AND class name is similar, it's likely reinvention
                if base_match_ratio >= 0.7 and target_name != cls.name:
                    # Also check name similarity
                    name_ratio = difflib.SequenceMatcher(
                        None, target_name.lower(), cls.name.lower()
                    ).ratio()

                    combined_score: float = (base_match_ratio + name_ratio) / 2

                    if combined_score >= threshold and not any(
                        m[0] == cls.name for m in matches
                    ):
                        # Determine relationship type
                        if cls.inherits_from:
                            relationship = f"Similar to {cls.name} which inherits from {cls.inherits_from}"
                        else:
                            relationship = "Similar base pattern"

                        matches.append((cls.name, combined_score))

        return sorted(matches, key=lambda x: x[1], reverse=True)

    def find_similar_classes(
        self, target_name: str, threshold: float = 0.6
    ) -> list[tuple[str, float]]:
        """Find core classes with similar names using Levenshtein similarity."""
        import difflib

        matches: list[tuple[str, float]] = []

        # 1. Exact name match check first
        for cls in self.classes:
            if cls.name == target_name:
                return [(cls.name, 1.0)]

        # 2. Levenshtein distance (traditional similarity)
        for cls in self.classes:
            ratio = difflib.SequenceMatcher(
                None, target_name.lower(), cls.name.lower()
            ).ratio()
            if ratio >= threshold:
                matches.append((cls.name, ratio))

        # Also check exports
        for exported_name in self.exports.keys():
            ratio = difflib.SequenceMatcher(
                None, target_name.lower(), exported_name.lower()
            ).ratio()
            if ratio >= threshold and not any(m[0] == exported_name for m in matches):
                matches.append((exported_name, ratio))

        # 3. Semantic keyword matching (DYNAMIC - based on actual class content)
        semantic_matches = self._semantic_similarity_match(
            target_name, threshold=threshold - 0.2
        )
        for cls_name, score in semantic_matches:
            if not any(m[0] == cls_name for m in matches):
                matches.append((cls_name, score))

        # 4. Inheritance chain analysis (catches reinventions of same pattern)
        inheritance_matches = self._find_similar_by_inheritance(
            target_name, threshold=threshold - 0.1
        )
        for cls_name, score in inheritance_matches:
            if not any(m[0] == cls_name for m in matches):
                matches.append((cls_name, score))

        return sorted(matches, key=lambda x: x[1], reverse=True)

    def _scan_file(self, file_path: Path) -> FileInfo | None:
        """Parse a Python file and extract class definitions."""
        try:
            content = file_path.read_text()
            lines = content.split("\n")
            line_count = len(lines)
            tree = ast.parse(content, filename=str(file_path))

            class_names: list[str] = []
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    # Check if this is a Protocol class
                    is_protocol = False
                    for base in node.bases:
                        if isinstance(base, ast.Name) and base.id == "Protocol":
                            is_protocol = True
                            break

                    # Extract base classes
                    bases: list[str] = []
                    for base in node.bases:
                        if isinstance(base, ast.Name):
                            bases.append(base.id)
                        elif isinstance(base, ast.Subscript):
                            if isinstance(base.value, ast.Name):
                                bases.append(base.value.id)

                    # Extract generic parameters
                    generic_params: list[str] = []
                    for decorator in node.decorator_list:
                        if isinstance(decorator, ast.Subscript):
                            if isinstance(decorator.value, ast.Name):
                                if decorator.value.id == "Generic":
                                    idx_obj = decorator.slice

                                    # Handle Python 3.9- Index vs 3.10+ Tuple
                                    if isinstance(idx_obj, ast.Index):
                                        if isinstance(
                                            getattr(idx_obj, "value", None),
                                            (ast.Name, ast.Tuple),
                                        ):
                                            idx_obj = getattr(idx_obj, "value", idx_obj)

                                    # Process the index object
                                    if isinstance(idx_obj, ast.Name):
                                        generic_params.append(idx_obj.id)
                                    elif isinstance(idx_obj, list):
                                        for elt in idx_obj:
                                            if isinstance(elt, ast.Name):
                                                generic_params.append(elt.id)

                    # Extract docstring as purpose
                    purpose = ""
                    if node.body and isinstance(node.body[0], ast.Expr):
                        if isinstance(node.body[0].value, ast.Constant):
                            purpose = str(node.body[0].value.value)[:200]  # Truncate

                    # Extract method names and signatures
                    methods: list[str] = []
                    method_signatures: dict[str, str] = {}
                    for item in node.body:
                        if isinstance(
                            item, ast.FunctionDef
                        ) and not item.name.startswith("_"):
                            methods.append(item.name)
                            sig = self._extract_method_signature(item)
                            method_signatures[item.name] = sig

                    # Extract dataclass fields
                    fields: dict[str, str] = {}

                    def is_dataclass_decorator(dec: ast.expr) -> bool:
                        if isinstance(dec, ast.Name) and dec.id == "dataclass":
                            return True
                        if isinstance(dec, ast.Call):
                            if (
                                isinstance(dec.func, ast.Name)
                                and dec.func.id == "dataclass"
                            ):
                                return True
                        return False

                    has_dataclass_decorator = any(
                        is_dataclass_decorator(d) for d in node.decorator_list
                    )

                    if has_dataclass_decorator or is_protocol:
                        for item in node.body:
                            if isinstance(item, ast.AnnAssign):
                                # Field with type annotation
                                if isinstance(item.target, ast.Name):
                                    field_name = item.target.id
                                    field_type = "Any"
                                    if item.annotation:
                                        field_type = self._extract_annotation_str(
                                            item.annotation
                                        )
                                    fields[field_name] = field_type

                    # Also check for __slots__ tuple (used by PipelineContext instead of @dataclass)
                    for item in node.body:
                        if isinstance(item, ast.Assign):
                            for target in item.targets:
                                if (
                                    isinstance(target, ast.Name)
                                    and target.id == "__slots__"
                                ):
                                    if isinstance(item.value, ast.Tuple):
                                        for elt in item.value.elts:
                                            if isinstance(
                                                elt, ast.Constant
                                            ) and isinstance(elt.value, str):
                                                # Slot name is a valid field
                                                fields[elt.value] = (
                                                    "Any"  # Type not specified in slots
                                                )

                    class_info = CoreClassInfo(
                        name=node.name,
                        file_path=str(file_path.relative_to(self.core_module_path)),
                        line_number=node.lineno,
                        generic_params=generic_params,
                        inherits_from=bases[0] if bases else None,
                        purpose=purpose,
                        key_methods=methods,
                        method_signatures=method_signatures,
                        fields=fields,
                        is_protocol=is_protocol,
                    )
                    self.classes.append(class_info)
                    class_names.append(class_info.name)

            has_exports = any("__all__" in line for line in lines)

            return FileInfo(
                path=str(file_path.relative_to(self.core_module_path)),
                line_count=line_count,
                class_count=len(class_names),
                has_exports=has_exports,
            )

        except SyntaxError as e:
            print(f"⚠️  Syntax error in {file_path}: {e}", file=__import__("sys").stderr)
            return None
        except Exception as e:
            print(f"⚠️  Error scanning {file_path}: {e}", file=__import__("sys").stderr)
            return None

    def _extract_method_signature(self, func_node: ast.FunctionDef) -> str:
        """Extract method signature including parameters and return type."""
        args = func_node.args

        # Collect parameter names with types
        params: list[str] = []

        # Regular arguments
        num_defaults = len(args.defaults)
        for i, arg in enumerate(args.args):
            param_str = arg.arg
            if arg.annotation:
                param_type = self._extract_annotation_str(arg.annotation)
                param_str += f": {param_type}"

            # Check if this argument has a default value
            default_idx = i - (len(args.args) - num_defaults)
            if default_idx >= 0:
                param_str += " = ..."

            params.append(param_str)

        # *args
        if args.vararg:
            vararg_type = ""
            if args.vararg.annotation:
                vararg_type = (
                    f": {self._extract_annotation_str(args.vararg.annotation)}"
                )
            params.append(f"*{args.vararg.arg}{vararg_type}")

        # Keyword-only arguments
        num_kw_defaults = len(args.kw_defaults)
        for i, arg in enumerate(args.kwonlyargs):
            param_str = arg.arg
            if arg.annotation:
                param_type = self._extract_annotation_str(arg.annotation)
                param_str += f": {param_type}"

            # Check default
            if i < num_kw_defaults and args.kw_defaults[i] is not None:
                param_str += " = ..."

            params.append(f"*{param_str}")

        # **kwargs
        if args.kwarg:
            kwarg_type = ""
            if args.kwarg.annotation:
                kwarg_type = f": {self._extract_annotation_str(args.kwarg.annotation)}"
            params.append(f"**{args.kwarg.arg}{kwarg_type}")

        # Return type
        return_type = ""
        if func_node.returns:
            return_type = f" -> {self._extract_annotation_str(func_node.returns)}"

        return f"({', '.join(params)}){return_type}"

    def _extract_annotation_str(self, node: ast.AST) -> str:
        """Convert AST annotation to string representation."""
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Subscript):
            # Generic type like list[str] or PipelineContext[T]
            value = self._extract_annotation_str(node.value)
            slice_val = self._extract_annotation_str(node.slice)
            return f"{value}[{slice_val}]"
        if isinstance(node, ast.Attribute):
            # Module.attribute style
            value = self._extract_annotation_str(node.value)
            return f"{value}.{node.attr}"
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Tuple):
            elts = [self._extract_annotation_str(e) for e in node.elts]
            return ", ".join(elts)
        return "Any"

    def _scan_exports(self, init_file: Path) -> None:
        """Scan __init__.py files for re-exports."""
        if init_file.name != "__init__.py":
            return

        try:
            content = init_file.read_text()
            tree = ast.parse(content)

            # Find __all__ definitions
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id == "__all__":
                            if isinstance(node.value, ast.List):
                                for elt in node.value.elts:
                                    if isinstance(elt, ast.Constant):
                                        key_value = elt.value
                                        if isinstance(key_value, str):
                                            self.exports[key_value] = str(
                                                init_file.relative_to(
                                                    self.core_module_path
                                                )
                                            )

        except Exception as e:
            print(
                f"⚠️  Error scanning exports from {init_file}: {e}",
                file=__import__("sys").stderr,
            )

    def find_class(self, class_name: str) -> CoreClassInfo | None:
        """Find a class by name in the scanned core module.

        Used by violation detectors to check if referenced classes exist.
        Case-sensitive lookup against actual class definitions.
        """
        for cls in self.classes:
            if cls.name == class_name:
                return cls
        return None

    def is_valid_context_field(self, field_name: str) -> bool:
        """Check if a field name is valid based on scanned context classes.

        Used by CONTEXT_ATTRIBUTE_ERROR detector to validate field access.
        Returns True if any context-like class has this field in its fields dict.
        """
        for cls in self.classes:
            # Check if this looks like a context/data class with the field
            if field_name in cls.fields:
                return True
        return False

    def count_class_methods(self, class_name: str) -> int:
        """Count the number of public methods in a class.

        Used by SRP_VIOLATION detector to enforce Single Responsibility Principle.
        Returns 0 if class not found.
        """
        cls = self.find_class(class_name)
        if cls is None:
            return 0
        return len(cls.key_methods)

    def get_all_core_classes(self) -> list[CoreClassInfo]:
        """Get all scanned core classes."""
        return self.classes.copy()

    def get_all_source_files(self) -> list[str]:
        """Get source code of all Python files in the module."""
        sources = []
        for py_file in self.core_module_path.rglob("*.py"):
            if "__pycache__" not in str(py_file):
                try:
                    sources.append(py_file.read_text())
                except Exception:
                    pass
        return sources

    def get_module_source(self, module_path: Path | None = None) -> str | None:
        """Get combined source code of all Python files."""
        # Combine all source files for AST analysis
        sources = self.get_all_source_files()
        return "\n".join(sources) if sources else None

    def create_core_class_info_from_node(
        self, node: ast.ClassDef, is_spec_class: bool = False
    ) -> CoreClassInfo | None:
        """Create a CoreClassInfo from an AST class node."""
        # Extract docstring as purpose (for spec classes)
        purpose = ""
        if node.body and isinstance(node.body[0], ast.Expr):
            if isinstance(node.body[0].value, ast.Constant):
                purpose = str(node.body[0].value.value)[:200]

        # Extract field names from __slots__ or AnnAssign
        fields: dict[str, str] = {}
        slots_list: list[str] = []

        for item in node.body:
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id == "__slots__":
                        if isinstance(item.value, (ast.List, ast.Tuple)):
                            slots_list = [
                                e.value if isinstance(e, ast.Constant) else ""
                                for e in item.value.elts
                                if isinstance(e, ast.Constant)
                                and isinstance(e.value, str)
                            ]
                            fields = dict.fromkeys(slots_list, "Any")

            elif isinstance(item, ast.AnnAssign):
                if isinstance(item.target, ast.Name):
                    field_name = item.target.id
                    field_type = "Any"
                    if item.annotation:
                        field_type = self._extract_annotation_str(item.annotation)
                    fields[field_name] = field_type

        return CoreClassInfo(
            name=node.name,
            file_path=str(self.core_module_path),
            line_number=node.lineno,
            purpose=purpose,
            key_methods=[],
            fields=fields,
            is_protocol=is_spec_class,  # Treat as spec class if requested
        )
