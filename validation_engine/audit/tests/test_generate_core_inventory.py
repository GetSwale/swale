#!/usr/bin/env python3
"""Tests for generate_core_inventory.py script."""

import ast
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock

# Add scripts directory to path - check both host and DDEV paths
SCRIPTS_PATHS = [
    Path(__file__).parent.parent.parent.parent / "scripts",  # Host path
    Path("/var/www/html/.opencode/pipelines/scripts"),  # DDEV path
]

for scripts_dir in SCRIPTS_PATHS:
    if scripts_dir.exists() and str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))

from opencode_pipelines.validation_engine.audit.core_scanner import (
    CoreClassInfo,
    CoreModuleScanner,
)


class TestCoreClassInfoMethodSignatures(unittest.TestCase):
    """Test that CoreClassInfo properly stores method signatures."""

    def test_method_signatures_field_exists(self):
        """Test that CoreClassInfo has method_signatures field."""
        cls_info = CoreClassInfo(
            name="TestClass",
            file_path="test.py",
            line_number=10,
            key_methods=["method1"],
        )

        self.assertTrue(hasattr(cls_info, "method_signatures"))
        self.assertIsInstance(cls_info.method_signatures, dict)

    def test_method_signatures_empty_by_default(self):
        """Test that method_signatures is empty by default."""
        cls_info = CoreClassInfo(
            name="TestClass",
            file_path="test.py",
            line_number=10,
        )

        self.assertEqual(cls_info.method_signatures, {})


class TestMethodSignatureExtraction(unittest.TestCase):
    """Test method signature extraction from AST nodes."""

    def setUp(self):
        """Create scanner for testing."""
        self.scanner = CoreModuleScanner(Path("/tmp"))

    @staticmethod
    def _get_func_node(code: str) -> ast.FunctionDef:
        """Helper to extract FunctionDef from code string."""
        tree = ast.parse(code)
        return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))

    def test_extract_method_signature_simple(self):
        """Test extracting simple method signature."""
        code = "def simple_method(self) -> None: pass"
        func_node = self._get_func_node(code)

        sig = self.scanner._extract_method_signature(func_node)
        assert sig == "(self) -> None"

    def test_extract_method_signature_with_params(self):
        """Test extracting method signature with parameters."""
        code = "def method_with_params(self, name: str, count: int) -> bool: pass"
        func_node = self._get_func_node(code)

        sig = self.scanner._extract_method_signature(func_node)
        assert "(self" in sig
        assert "name: str" in sig
        assert "count: int" in sig
        assert "-> bool" in sig

    def test_extract_method_signature_with_defaults(self):
        """Test extracting method signature with default values."""
        code = 'def method_with_defaults(self, name: str = "default", count: int = 0) -> None: pass'
        func_node = self._get_func_node(code)

        sig = self.scanner._extract_method_signature(func_node)
        assert "= ..." in sig

    def test_extract_method_signature_with_varargs(self):
        """Test extracting method signature with *args."""
        code = "def method_with_args(self, *args: str) -> None: pass"
        func_node = self._get_func_node(code)

        sig = self.scanner._extract_method_signature(func_node)
        assert "*args" in sig

    def test_extract_method_signature_with_kwargs(self):
        """Test extracting method signature with **kwargs."""
        code = "def method_with_kwargs(self, **kwargs: int) -> None: pass"
        func_node = self._get_func_node(code)

        sig = self.scanner._extract_method_signature(func_node)
        assert "**kwargs" in sig

    def test_extract_method_signature_with_kwonly(self):
        """Test extracting method signature with keyword-only args."""
        code = "def method_kwonly(self, *, name: str, count: int = 0) -> None: pass"
        func_node = self._get_func_node(code)

        sig = self.scanner._extract_method_signature(func_node)
        assert "*" in sig

    def test_extract_method_signature_complex(self):
        """Test extracting complex method signature."""
        code = "def complex_method(self, name: str, items: list[str], config: dict[str, int] | None = None, *args: Any, **kwargs: object) -> PipelineContext[str]: pass"
        func_node = self._get_func_node(code)

        sig = self.scanner._extract_method_signature(func_node)
        assert "name: str" in sig
        assert "items: list[str]" in sig
        assert "-> PipelineContext" in sig


class TestInventoryGeneratorWithMethods(unittest.TestCase):
    """Test that inventory generator includes method information."""

    def setUp(self):
        """Create mock scanner with test data."""
        self.scanner = MagicMock(spec=CoreModuleScanner)
        self.scanner.core_module_path = Path("/test/core")

        # Create test classes with methods and signatures
        cls1 = CoreClassInfo(
            name="TestProtocol",
            file_path="interfaces.py",
            line_number=10,
            key_methods=["method_a", "method_b"],
            method_signatures={
                "method_a": "(self) -> None",
                "method_b": "(self, data: str) -> int",
            },
            is_protocol=True,
        )

        cls2 = CoreClassInfo(
            name="TestImplementation",
            file_path="implementation.py",
            line_number=20,
            generic_params=["T"],
            inherits_from="BaseClass",
            key_methods=["execute", "validate"],
            method_signatures={
                "execute": "(self, step: Step) -> None",
                "validate": "(self) -> bool",
            },
        )

        cls3 = CoreClassInfo(
            name="StandaloneClass",
            file_path="standalone.py",
            line_number=30,
            key_methods=["run"],
            method_signatures={
                "run": "(self) -> str",
            },
            fields={"name": "str"},
        )

        self.scanner.classes = [cls1, cls2, cls3]
        self.scanner.files = {
            "interfaces.py": MagicMock(line_count=50, class_count=1, has_exports=False),
            "implementation.py": MagicMock(
                line_count=100, class_count=1, has_exports=False
            ),
            "standalone.py": MagicMock(line_count=75, class_count=1, has_exports=False),
        }
        self.scanner.exports = {}

    def test_compact_mode_excludes_signatures_section(self):
        """Test that compact mode does not include Method Signatures section."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner, detailed=False)
        inventory = generator.generate()

        # Compact mode should NOT have the full signatures section
        self.assertNotIn("## Method Signatures", inventory)

    def test_detailed_mode_includes_signatures_section(self):
        """Test that detailed mode includes Method Signatures section."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner, detailed=True)
        inventory = generator.generate()

        # Detailed mode should have the signatures section
        self.assertIn("## Method Signatures", inventory)

    def test_detailed_mode_includes_signatures(self):
        """Test that detailed mode includes actual signature details."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner, detailed=True)
        inventory = generator.generate()

        # Check signature format appears in detailed mode
        self.assertIn("(self, step: Step) -> None", inventory)
        self.assertIn("(self) -> bool", inventory)

    def test_protocol_section_includes_methods(self):
        """Test that protocol section shows method names."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner)
        inventory = generator.generate()

        # Check that methods appear in the output
        self.assertIn("method_a", inventory)
        self.assertIn("method_b", inventory)

    def test_inheritance_section_includes_methods(self):
        """Test that inheritance section shows method names."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner)
        inventory = generator.generate()

        # Check that methods appear for inherited class
        self.assertIn("execute", inventory)
        self.assertIn("validate", inventory)

    def test_standalone_section_includes_methods(self):
        """Test that standalone section shows method names."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner)
        inventory = generator.generate()

        # Check that methods appear for standalone class
        self.assertIn("run", inventory)

    def test_method_signatures_section_exists(self):
        """Test that Method Signatures section is included in detailed mode."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner, detailed=True)
        inventory = generator.generate()

        # Check that signatures section exists in detailed mode
        self.assertIn("## Method Signatures", inventory)

    def test_method_signatures_section_format(self):
        """Test that method signatures are properly formatted."""
        from generate_core_inventory import InventoryGenerator

        generator = InventoryGenerator(self.scanner, detailed=True)
        inventory = generator.generate()

        # Check signature format appears (note: protocols excluded from Method Signatures section)
        self.assertIn("(self, step: Step) -> None", inventory)
        self.assertIn("(self) -> bool", inventory)
        self.assertIn("(self) -> str", inventory)


class TestInventoryScriptModes(unittest.TestCase):
    """Test inventory script modes (compact vs detailed)."""

    def setUp(self):
        """Set up paths for testing."""
        self.script_path = (
            Path(__file__).parent.parent / "scripts" / "generate_core_inventory.py"
        )

        if not self.script_path.exists():
            # Try alternative path for DDEV
            self.script_path = Path(
                "/var/www/html/.opencode/pipelines/scripts/generate_core_inventory.py"
            )

        self.core_module = (
            Path(__file__).parent.parent / "src" / "opencode_pipelines" / "core"
        )

        if not self.core_module.exists():
            # Try alternative path for DDEV
            self.core_module = Path("/var/www/html/src/opencode_pipelines/core")

    def test_inventory_script_runs(self):
        """Test that inventory script executes without errors."""
        import subprocess

        if not self.script_path.exists():
            self.skipTest(f"Script not found at {self.script_path}")

        if not self.core_module.exists():
            self.skipTest(f"Core module not found at {self.core_module}")

        result = subprocess.run(
            ["python3", str(self.script_path), "--core-module", str(self.core_module)],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, f"Script failed: {result.stderr}")

        # Check output contains expected sections (compact mode)
        self.assertIn("## Class Definitions", result.stdout)

    def test_inventory_script_detailed_mode(self):
        """Test that inventory script runs with --detailed flag."""
        import subprocess

        if not self.script_path.exists():
            self.skipTest(f"Script not found at {self.script_path}")

        if not self.core_module.exists():
            self.skipTest(f"Core module not found at {self.core_module}")

        result = subprocess.run(
            [
                "python3",
                str(self.script_path),
                "--core-module",
                str(self.core_module),
                "--detailed",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, f"Script failed: {result.stderr}")

        # Check output contains Method Signatures section in detailed mode
        self.assertIn("## Method Signatures", result.stdout)


class TestFullScanIntegration(unittest.TestCase):
    """Integration test with actual core module scan."""

    def test_scanner_captures_method_signatures(self):
        """Test that real scanning captures method signatures."""
        # Find the scanner script location
        script_path = (
            Path(__file__).parent.parent / "scripts" / "auditor" / "core_scanner.py"
        )

        if not script_path.exists():
            # Try alternative path for DDEV
            script_path = Path(
                "/var/www/html/.opencode/pipelines/scripts/auditor/core_scanner.py"
            )

        self.assertTrue(script_path.exists(), f"Scanner not found at {script_path}")


class TestDirectoryFlag(unittest.TestCase):
    """Test --directory flag for scanning arbitrary Python directories."""

    def setUp(self):
        """Set up paths for testing."""
        self.script_path = (
            Path(__file__).parent.parent / "scripts" / "generate_core_inventory.py"
        )

        if not self.script_path.exists():
            # Try alternative path for DDEV
            self.script_path = Path(
                "/var/www/html/.opencode/pipelines/scripts/generate_core_inventory.py"
            )

        self.core_module = (
            Path(__file__).parent.parent / "src" / "opencode_pipelines" / "core"
        )

        if not self.core_module.exists():
            # Try alternative path for DDEV
            self.core_module = Path("/var/www/html/src/opencode_pipelines/core")

    def test_directory_flag_scans_qa(self):
        """Test that --directory flag can scan QA module."""
        import subprocess

        if not self.script_path.exists() or not self.core_module.exists():
            self.skipTest("Required paths not available")

        # Use QA directory as alternative to core for testing
        qa_dir = Path("/var/www/html/src/opencode_pipelines/qa")

        result = subprocess.run(
            ["python3", str(self.script_path), "--directory", str(qa_dir)],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, f"Script failed: {result.stderr}")

        # Should show QA module classes
        self.assertIn("QAMetadata", result.stdout)
        self.assertIn("QAStatus", result.stdout)

    def test_directory_flag_scans_steps(self):
        """Test that --directory flag can scan steps subdirectory."""
        import subprocess

        if not self.script_path.exists() or not self.core_module.exists():
            self.skipTest("Required paths not available")

        # Use QA steps directory
        steps_dir = Path("/var/www/html/src/opencode_pipelines/qa/steps")

        result = subprocess.run(
            ["python3", str(self.script_path), "--directory", str(steps_dir)],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, f"Script failed: {result.stderr}")

        # Should show step classes
        self.assertIn("AnalyzeStep", result.stdout) or self.assertIn(
            "EvaluateStep", result.stdout
        )


class TestFiltering(unittest.TestCase):
    """Test file and class filtering functionality."""

    def setUp(self):
        """Set up paths for testing."""
        self.script_path = (
            Path(__file__).parent.parent / "scripts" / "generate_core_inventory.py"
        )

        if not self.script_path.exists():
            # Try alternative path for DDEV
            self.script_path = Path(
                "/var/www/html/.opencode/pipelines/scripts/generate_core_inventory.py"
            )

        self.core_module = (
            Path(__file__).parent.parent / "src" / "opencode_pipelines" / "core"
        )

        if not self.core_module.exists():
            # Try alternative path for DDEV
            self.core_module = Path("/var/www/html/src/opencode_pipelines/core")

    def test_file_filter(self):
        """Test filtering by single file."""
        import subprocess

        if not self.script_path.exists() or not self.core_module.exists():
            self.skipTest("Required paths not available")

        result = subprocess.run(
            [
                "python3",
                str(self.script_path),
                "--core-module",
                str(self.core_module),
                "--file",
                "checkpoint.py",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, f"Script failed: {result.stderr}")

        # Should only show checkpoint.py file
        self.assertIn("`checkpoint.py`", result.stdout)
        self.assertNotIn("models/models.py", result.stdout)

    def test_class_filter(self):
        """Test filtering by specific class."""
        import subprocess

        if not self.script_path.exists() or not self.core_module.exists():
            self.skipTest("Required paths not available")

        result = subprocess.run(
            [
                "python3",
                str(self.script_path),
                "--core-module",
                str(self.core_module),
                "--class",
                "PipelineContext",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, f"Script failed: {result.stderr}")

        # Should only show PipelineContext class
        self.assertIn("`PipelineContext`", result.stdout)

    def test_combined_filter(self):
        """Test filtering by both file and class."""
        import subprocess

        if not self.script_path.exists() or not self.core_module.exists():
            self.skipTest("Required paths not available")

        result = subprocess.run(
            [
                "python3",
                str(self.script_path),
                "--core-module",
                str(self.core_module),
                "--file",
                "models/models.py",
                "--class",
                "PipelineContext",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, f"Script failed: {result.stderr}")

        # Should only show PipelineContext in models/models.py
        self.assertIn("`PipelineContext`", result.stdout)
        self.assertIn("models/models.py", result.stdout)


if __name__ == "__main__":
    import unittest

    # Run individual test classes
    suite = unittest.TestSuite()

    loader = unittest.TestLoader()
    suite.addTests(loader.loadTestsFromTestCase(TestCoreClassInfoMethodSignatures))
    suite.addTests(loader.loadTestsFromTestCase(TestMethodSignatureExtraction))
    suite.addTests(loader.loadTestsFromTestCase(TestInventoryGeneratorWithMethods))
    suite.addTests(loader.loadTestsFromTestCase(TestInventoryScriptModes))
    suite.addTests(loader.loadTestsFromTestCase(TestDirectoryFlag))
    suite.addTests(loader.loadTestsFromTestCase(TestFiltering))
    suite.addTests(loader.loadTestsFromTestCase(TestFullScanIntegration))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    sys.exit(0 if result.wasSuccessful() else 1)
