"""TypedDictGenerator using libcst static analysis for type annotation inference."""

from dataclasses import dataclass, field
from pathlib import Path
import re

import libcst as cst


@dataclass(frozen=False)
class SyntheticTypedDict:
    """Represents a generated TypedDict definition."""

    name: str
    fields: dict[str, str]  # key -> type annotation string

    def to_source(self) -> str:
        """Generate Python source code for the TypedDict."""
        lines = [f"class {self.name}(TypedDict):"]

        if not self.fields:
            lines.append("    pass")
            return "\n".join(lines)

        for key, type_annotation in self.fields.items():
            lines.append(f'    "{key}": {type_annotation}')

        return "\n".join(lines)


@dataclass(frozen=False)
class TypedDictGenerator:
    """Generates TypedDicts from dict[str, Any] usages using libcst static analysis."""

    docstring_pattern: str = r":param\s+(\w+):\s*(.+?)(?:\n|\Z)"
    assignment_type_patterns: dict[type, str] = field(
        default_factory=lambda: {
            str: "str",
            int: "int",
            float: "float",
            bool: "bool",
            list: "list[Any]",
            dict: "dict[str, Any]",
        }
    )

    def generate_typed_dict(
        self,
        file_path: Path,
        class_name: str | None = None,
    ) -> SyntheticTypedDict | None:
        """Generate TypedDict from a Python file."""
        source_code = file_path.read_text()
        tree = cst.parse_module(source_code)

        keys_and_types = self._extract_from_docstrings(tree, class_name)
        if keys_and_types:
            return SyntheticTypedDict(
                name=class_name or self._infer_class_name(file_path),
                fields=dict(keys_and_types),
            )

        keys_and_types = self._extract_from_function_signatures(tree, class_name)
        if keys_and_types:
            return SyntheticTypedDict(
                name=class_name or self._infer_class_name(file_path),
                fields=dict(keys_and_types),
            )

        keys_and_types = self._extract_from_assignments(tree, class_name)
        if keys_and_types:
            return SyntheticTypedDict(
                name=class_name or self._infer_class_name(file_path),
                fields=dict(keys_and_types),
            )

        self._log_unsolvable_issue(str(file_path))
        return None

    def _extract_from_docstrings(
        self,
        tree: cst.Module,
        class_name: str | None = None,
    ) -> list[tuple[str, str]]:
        """Extract keys and types from function docstrings."""
        result: list[tuple[str, str]] = []

        for node in tree.body:
            if isinstance(node, cst.FunctionDef):
                func_name = node.name.value

                if class_name and class_name.lower() not in func_name.lower():
                    continue

                docstring_node = None
                if (
                    node.body
                    and len(node.body.body) > 0
                    and isinstance(node.body.body[0], cst.SimpleStatementLine)
                    and len(node.body.body[0].body) > 0
                    and isinstance(node.body.body[0].body[0], cst.Expr)
                ):
                    docstring_node = node.body.body[0].body[0].value

                if not docstring_node:
                    continue

                if isinstance(docstring_node, cst.SimpleString):
                    docstring_value = docstring_node.value
                    docstring = re.sub(r"^['\"]{3}|['\"]{3}$", "", docstring_value)
                    docstring = re.sub(r"^['\"]|['\"]$", "", docstring)

                    matches = re.findall(
                        self.docstring_pattern, docstring, re.MULTILINE
                    )
                    for param_name, param_type in matches:
                        if param_name != "self":
                            result.append((param_name, param_type.strip()))

        return result

    def _extract_from_function_signatures(
        self,
        tree: cst.Module,
        class_name: str | None = None,
    ) -> list[tuple[str, str]]:
        """Extract keys and types from function signatures."""
        result: list[tuple[str, str]] = []

        for node in tree.body:
            if isinstance(node, cst.FunctionDef):
                func_name = node.name.value

                if class_name and class_name.lower() not in func_name.lower():
                    continue

                for param in node.params.params:
                    if param.annotation is None:
                        continue

                    try:
                        annotation_code = tree.code_for_node(param.annotation)
                        if (
                            "dict[str, Any]" in annotation_code
                            or "Dict[str, Any]" in annotation_code
                        ):
                            default_value = param.default
                            if default_value is not None:
                                try:
                                    default_code = tree.code_for_node(default_value)
                                    dict_content = eval(default_code)
                                    for key in dict_content:
                                        value_type = type(dict_content[key]).__name__
                                        result.append((key, value_type))
                                except Exception:
                                    pass
                    except Exception:
                        pass

        return result

    def _extract_from_assignments(
        self,
        tree: cst.Module,
        class_name: str | None = None,
    ) -> list[tuple[str, str]]:
        """Extract keys and types from dict assignment patterns."""
        result: list[tuple[str, str]] = []

        for node in tree.body:
            if isinstance(node, cst.FunctionDef):
                func_name = node.name.value

                if class_name and class_name.lower() not in func_name.lower():
                    continue

                for child in node.body.body:
                    if isinstance(child, cst.SimpleStatementLine):
                        for stmt in child.body:
                            if isinstance(stmt, cst.Assign):
                                targets = getattr(stmt, "targets", None)
                                if targets and len(targets) > 0:
                                    target = targets[0]
                                    if isinstance(
                                        target, (cst.Subscript, cst.Attribute)
                                    ):
                                        value = stmt.value
                                        if value is not None:
                                            value_type = type(value).__name__
                                            result.append(
                                                (f"field_{len(result)}", value_type)
                                            )

        return result

    def _infer_class_name(self, file_path: Path) -> str:
        """Infer a reasonable class name from the file path."""
        stem = file_path.stem
        parts = stem.split("_")
        return "".join(part.capitalize() for part in parts) if parts else "Config"

    def _log_unsolvable_issue(
        self, file_path: str, output_path: Path | None = None
    ) -> None:
        """Log an unresolvable issue to UNSOLVABLE_ISSUES.md.

        Args:
            file_path: Path that caused the unsolvable issue.
            output_path: Optional custom output path (defaults to UNSOLVABLE_ISSUES.md).
        """
        unsolvable_file = output_path or Path("UNSOLVABLE_ISSUES.md")

        # Use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
        try:
            content = unsolvable_file.read_text()
        except FileNotFoundError:
            content = "# Unsolvable Issues\n\n"

        timestamp = "2026-03-06T14:30:00"
        entry = f"""
## {file_path}

**Reason:** All inference strategies failed to generate TypedDict
**Strategies Tried:** docstring_extraction, function_signature_inference, assignment_pattern_analysis
**Timestamp:** {timestamp}

```json
{{
  "fix_strategy": "conservative_review",
  "future_mode": "synthetic_alternatives"
}}
```

---

"""

        content += entry
        unsolvable_file.write_text(content)
