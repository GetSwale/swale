"""Test metadata module for core module tests.

This module provides a MetadataFixture class that is re-exported from conftest.py
for convenience. For detailed documentation, see the MetadataFixture class in conftest.py.

By using a dedicated test metadata class, we avoid:
1. Domain leakage (core tests shouldn't import QA types)
2. Explicit Any types (which mypy forbids)
3. Naked object types (which reduce type safety)
"""

# Re-export MetadataFixture from conftest for convenience
from opencode_pipelines.core.tests.conftest import MetadataFixture

__all__ = ["MetadataFixture"]
