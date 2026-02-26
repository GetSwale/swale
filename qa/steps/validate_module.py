#!/usr/bin/env python3
"""Validate the evaluate module structure and imports."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

print("Validating evaluate module structure...")
print()

try:
    from opencode_pipelines.qa.steps.evaluate import (
        TestResult,
        extract_summary_info,
        parse_failure_entry,
        parse_unit_log,
        parse_kernel_log,
        extract_module_from_test_name,
        extract_filename_from_test_name,
        serialize_results,
        _module_root_from_php
    )
    print("✓ All imports successful")
    print()
    print(f"TestResult dataclass fields:")
    for field in TestResult.__dataclass_fields__.values():
        print(f"  - {field.name}: {field.type}")
    print()
    print("Module validation successful!")
except ImportError as e:
    print(f"✗ Import error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"✗ Error: {e}")
    sys.exit(1)

sys.exit(0)