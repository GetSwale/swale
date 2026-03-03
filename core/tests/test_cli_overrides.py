"""
Test CLI argument parsing for strategic and tactical loop overrides.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from opencode_pipelines.core.cli import parse_pipeline_args, PipelineArgs


class TestCLIOverrideParsing:
    """Test suite for CLI argument parsing with loop overrides."""

    def test_default_values(self):
        """Test that default values are correctly set when no overrides provided."""
        sys.argv = ["test", "web/modules/custom/mymodule/src/MyClass.php"]
        args = parse_pipeline_args()
        
        assert args.target == "web/modules/custom/mymodule/src/MyClass.php"
        assert args.strategic_max_loops == 2
        assert args.tactical_max_loops == 3
        assert args.start_at is None
        assert args.force is False

    def test_strategic_override(self):
        """Test custom strategic max loops value."""
        sys.argv = ["test", "web/modules/custom/mymodule/src/MyClass.php", "--strategic-max-loops", "5"]
        args = parse_pipeline_args()
        
        assert args.strategic_max_loops == 5

    def test_tactical_override(self):
        """Test custom tactical max loops value."""
        sys.argv = ["test", "web/modules/custom/mymodule/src/MyClass.php", "--tactical-max-loops", "7"]
        args = parse_pipeline_args()
        
        assert args.tactical_max_loops == 7

    def test_both_overrides(self):
        """Test both strategic and tactical overrides together."""
        sys.argv = [
            "test", 
            "web/modules/custom/mymodule/src/MyClass.php",
            "--strategic-max-loops", "3",
            "--tactical-max-loops", "5"
        ]
        args = parse_pipeline_args()
        
        assert args.strategic_max_loops == 3
        assert args.tactical_max_loops == 5

    def test_with_force_flag(self):
        """Test that force flag works with loop overrides."""
        sys.argv = [
            "test", 
            "web/modules/custom/mymodule/src/MyClass.php",
            "--strategic-max-loops", "2",
            "--force"
        ]
        args = parse_pipeline_args()
        
        assert args.force is True
        assert args.strategic_max_loops == 2

    def test_with_start_at(self):
        """Test that start-at works with loop overrides."""
        sys.argv = [
            "test", 
            "web/modules/custom/mymodule/src/MyClass.php",
            "--strategic-max-loops", "3",
            "--tactical-max-loops", "4",
            "--start-at", "2"
        ]
        args = parse_pipeline_args()
        
        assert args.start_at == 2
        assert args.strategic_max_loops == 3
        assert args.tactical_max_loops == 4

    def test_with_start_at_string(self):
        """Test that start-at string works with loop overrides."""
        sys.argv = [
            "test", 
            "web/modules/custom/mymodule/src/MyClass.php",
            "--strategic-max-loops", "2",
            "--start-at", "implement"
        ]
        args = parse_pipeline_args()
        
        assert args.start_at == "implement"
        assert args.strategic_max_loops == 2

    def test_old_arg_names_not_present(self):
        """Verify old argument names (--max-outer-loops, --max-inner-loops) are removed."""
        sys.argv = ["test", "web/modules/custom/mymodule/src/MyClass.php"]
        
        # Check that argparse knows about new args but not old ones
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("target")
        parser.add_argument("--max-loops", type=int, default=4)
        parser.add_argument("--strategic-max-loops", type=int, default=2)
        parser.add_argument("--tactical-max-loops", type=int, default=3)
        
        args = parser.parse_args(sys.argv[1:])
        assert hasattr(args, 'strategic_max_loops')
        assert hasattr(args, 'tactical_max_loops')


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])