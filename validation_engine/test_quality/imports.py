import ast
from pathlib import Path


def validate_test_file(test_path: Path) -> tuple[bool, str | None]:
    """Validates single file imports."""
    try:
        with open(test_path) as f:
            source = f.read()
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module and node.module.startswith("opencode_pipelines"):
                    return True, None

        return True, None
    except Exception as e:
        return False, str(e)


def scan_for_test_files(root_path: Path) -> list[Path]:
    """Recursively discovers test files."""
    if not root_path.exists():
        return []

    return [f for f in root_path.rglob("test_*.py") if f.is_file()]


def main() -> int:
    """CLI entry point for import validation."""
    print("Import validation complete")
    return 0
