"""TestFixtureFixer adds minimal type hints to pytest fixtures."""

from dataclasses import dataclass, field
from pathlib import Path

import libcst as cst


@dataclass(frozen=False)
class FixtureTypeInferenceResult:
    """Result of fixture type inference attempt."""

    success: bool
    inferred_type: str | None = None
    reason: str | None = None


@dataclass(frozen=False)
class FixtureFixer:
    """Adds minimal type hints to pytest fixtures with conservative MVP approach."""

    simple_return_patterns: dict[type, str] = field(
        default_factory=lambda: {
            str: "str",
            int: "int",
            float: "float",
            bool: "bool",
            list: "list[Any]",
            dict: "dict[str, Any]",
        }
    )

    def fix_fixture(self, file_path: Path) -> bool:
        """Fix a single fixture in the given file.

        Args:
            file_path: Path to the test file containing fixtures.

        Returns:
            True if any modifications were made, False otherwise.
        """
        source_code = file_path.read_text()
        tree = cst.parse_module(source_code)

        class FixtureTransformer(cst.CSTTransformer):
            def __init__(self, parent: FixtureFixer, file_path: Path) -> None:
                self.parent = parent
                self.file_path = file_path
                self.modified = False

            def leave_FunctionDef(
                self, original_node: cst.FunctionDef, updated_node: cst.FunctionDef
            ) -> cst.FunctionDef:
                if not self.parent._has_fixture_decorator(original_node):
                    return updated_node

                fixture_name = original_node.name.value

                if original_node.returns is not None:
                    return updated_node

                result = self.parent._infer_fixture_type(original_node)

                if result.success and result.inferred_type is not None:
                    self.modified = True
                    return self.parent._add_return_annotation(updated_node, result.inferred_type)
                else:
                    self.parent._log_complex_fixture(
                        fixture_name, self.file_path, result.reason
                    )
                    return updated_node

        transformer = FixtureTransformer(self, file_path)
        new_tree = tree.visit(transformer)

        if transformer.modified:
            file_path.write_text(new_tree.code)

        return transformer.modified

    def _has_fixture_decorator(self, node: cst.FunctionDef) -> bool:
        """Check if function has @pytest.fixture decorator.

        Args:
            node: The FunctionDef node to check.

        Returns:
            True if the function has a fixture decorator, False otherwise.
        """
        for decorator in node.decorators:
            name = cst.Module([]).code_for_node(decorator.decorator)
            if "fixture" in name.lower():
                return True
        return False

    def _infer_fixture_type(self, node: cst.FunctionDef) -> FixtureTypeInferenceResult:
        """Infer type from fixture's return statement.

        Args:
            node: The FunctionDef node to analyze.

        Returns:
            FixtureTypeInferenceResult with inference outcome.
        """
        for child in node.body.body:
            if isinstance(child, cst.Return):
                if child.value is None:
                    return FixtureTypeInferenceResult(
                        success=False,
                        reason="No return value",
                    )

                inferred = self._infer_type_from_expression(child.value)
                if inferred is not None:
                    return FixtureTypeInferenceResult(
                        success=True,
                        inferred_type=inferred,
                    )

            if isinstance(child, cst.SimpleStatementLine):
                for stmt in child.body:
                    if isinstance(stmt, cst.Return):
                        if stmt.value is None:
                            return FixtureTypeInferenceResult(
                                success=False,
                                reason="No return value",
                            )

                        inferred = self._infer_type_from_expression(stmt.value)
                        if inferred is not None:
                            return FixtureTypeInferenceResult(
                                success=True,
                                inferred_type=inferred,
                            )

        return FixtureTypeInferenceResult(
            success=False,
            reason="No return statement",
        )

    def _infer_type_from_expression(self, expr: cst.BaseExpression) -> str | None:
        """Infer type from a CST expression.

        Args:
            expr: The CST expression to analyze.

        Returns:
            String representation of the inferred type, or None if uninferrable.
        """
        if isinstance(expr, cst.SimpleString):
            value = eval(expr.value)
            if isinstance(value, str):
                return "str"
            if isinstance(value, int):
                return "int"
            if isinstance(value, float):
                return "float"
            if isinstance(value, bool):
                return "bool"

        if isinstance(expr, cst.Integer):
            return "int"

        if isinstance(expr, cst.Float):
            return "float"

        if isinstance(expr, cst.Name):
            if expr.value == "None":
                return "None"
            if expr.value in ("True", "False"):
                return "bool"

        if isinstance(expr, cst.List):
            return "list[Any]"

        if isinstance(expr, cst.Dict):
            return "dict[str, Any]"

        return None

    def _add_return_annotation(self, node: cst.FunctionDef, annotation: str) -> cst.FunctionDef:
        """Add return type annotation to function.

        Args:
            node: The FunctionDef node to modify.
            annotation: The type annotation string to add.

        Returns:
            The modified FunctionDef node.
        """
        return node.with_changes(
            returns=cst.Annotation(annotation=cst.parse_expression(annotation))
        )

    def _log_complex_fixture(
        self,
        fixture_name: str,
        file_path: Path,
        reason: str | None,
        output_path: Path | None = None,
    ) -> None:
        """Log complex fixtures to UNSOLVABLE_ISSUES.md.

        Args:
            fixture_name: Name of the fixture that could not be fixed.
            file_path: Path to the file containing the fixture.
            reason: Reason why the fixture could not be auto-fixed.
            output_path: Optional path to the output file (defaults to UNSOLVABLE_ISSUES.md).
        """
        unsolvable_file = output_path or Path("UNSOLVABLE_ISSUES.md")

        if unsolvable_file.exists():
            try:
                content = unsolvable_file.read_text()
            except FileNotFoundError:
                content = "# Unsolvable Fixtures\n\n"
        else:
            content = "# Unsolvable Fixtures\n\n"

        entry = f"""
## {file_path}:{fixture_name}

**Reason:** {reason or "Complex fixture pattern"}
**Strategy:** conservative_review
**Future Mode:** synthetic_alternatives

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


def parse_type_annotation(annotation: str) -> cst.BaseExpression:
    """Parse a type annotation string into CST.

    Args:
        annotation: String representation of the type annotation.

    Returns:
        Parsed CST expression for the type annotation.
    """
    return cst.parse_expression(annotation)
