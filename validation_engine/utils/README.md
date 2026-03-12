# Utils Module - Path Resolution Utilities

## Overview

The utils module provides shared utilities used across all validation components, with a focus on workspace/DDEV path resolution to eliminate hard-coded paths. This is an evergreen utility that supports the entire codebase's environment-aware file operations.

**Key Features:**
- Automatic host vs DDEV detection based on `IS_DDEV_PROJECT` environment variable
- Centralized path mapping: `/workspace` ↔ `/var/www/html`
- Type-safe Path objects for all file operations
- No hard-coded paths - centralizes all path resolution through a single utility class

## Quick Start

### Python: Get Project Root (Auto-Detects Environment)
```bash
ddev exec "python3 -c \"\
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver\
root = WorkspacePathResolver.get_project_root()\
print(f'Project root: {root}')\
print(f'Is DDEV: {WorkspacePathResolver.is_in_ddev()}')\
\""
```

### Python: Convert Relative Path to Absolute
```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

# Get project root (auto-detects host vs DDEV)
root = WorkspacePathResolver.get_project_root()

# Build absolute paths using relative paths from project root
target = root / "src/opencode_pipelines"
config_file = root / ".opencode/pipelines/pyproject.toml"

print(f"Target: {target}")
print(f"Config exists: {config_file.exists()}")
```

### Python: Explicit Host vs DDEV Paths
```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

# Force host workspace path (for scripts running on host)
host_path = WorkspacePathResolver.get_workspace_path("src/opencode_pipelines")

# Force DDEV container path (for scripts explicitly targeting container)
ddev_path = WorkspacePathResolver.get_ddev_path("src/opencode_pipelines")

print(f"Host: {host_path}")  # /workspace/src/opencode_pipelines
print(f"DDEV: {ddev_path}")  # /var/www/html/src/opencode_pipelines
```

## Architecture Diagram - Internal Structure

```
┌─────────────────────────────────────────────────────────────┐
│                    Utils Module Structure                    │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  WorkspacePathResolver (Class)                              │
│         ↓                                                    │
│  ┌──────────────────────────────────────────────┐           │
│  │ Constants                                    │           │
│  ├──────────────────────────────────────────────┤           │
│  │ HOST_WORKSPACE = "/workspace"                │           │
│  │ DDEV_CONTAINER_PATH = "/var/www/html"        │           │
│  └──────────────────────────────────────────────┘           │
│         ↓                                                    │
│  @classmethod methods:                                       │
│  ├─ get_workspace_path(relative) → Path                     │
│  ├─ get_ddev_path(relative) → Path                          │
│  ├─ is_in_ddev() → bool                                     │
│  └─ get_project_root() → Path (auto-detects)                │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Component Reference Table

| Method | Purpose | Returns | Example Usage |
|--------|---------|---------|---------------|
| `get_workspace_path(relative)` | Convert relative path to host workspace absolute path | `Path` | `WorkspacePathResolver.get_workspace_path("src/opencode_pipelines")` → `/workspace/src/...` |
| `get_ddev_path(relative)` | Convert relative path to DDEV container absolute path | `Path` | `WorkspacePathResolver.get_ddev_path("src/opencode_pipelines")` → `/var/www/html/src/...` |
| `is_in_ddev()` | Check if running inside DDEV container | `bool` | Returns True if `IS_DDEV_PROJECT == "true"` |
| `get_project_root()` | Get project root path, auto-detecting host vs container | `Path` | Returns `/workspace` or `/var/www/html` based on environment |

## Usage Patterns

### Pattern 1: Standard Path Resolution (Recommended)
```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

# Always use get_project_root() for standard operations
root = WorkspacePathResolver.get_project_root()
target = root / "src/opencode_pipelines"

with target.open() as f:
    content = f.read()
```

### Pattern 2: Environment-Aware Operations
```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

root = WorkspacePathResolver.get_project_root()
is_ddev = WorkspacePathResolver.is_in_ddev()

if is_ddev:
    # DDEV-specific logic
    log_path = root / "tmp/validation.log"
else:
    # Host-specific logic  
    log_path = root / "workspace_tmp/validation.log"
```

### Pattern 3: Explicit Path Type (When Needed)
```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

# When you need to explicitly target one environment
if WorkspacePathResolver.is_in_ddev():
    # Already in DDEV, use host paths for cross-container operations
    config = WorkspacePathResolver.get_workspace_path("pyproject.toml")
else:
    # On host, use DDEV paths for container operations
    config = WorkspacePathResolver.get_ddev_path(".opencode/pipelines/pyproject.toml")
```

## Testing Reference

```bash
# Run utils module tests
cd .opencode/pipelines && python -m pytest src/opencode_pipelines/validation_engine/tests/utils/test_path_resolver.py -v --tb=short

# Test coverage: 1 test file covering workspace/DDEV mapping, auto-detection logic
```

## Agent Instructions

### Understanding Path Resolution

The `WorkspacePathResolver` class eliminates hard-coded paths by providing a single source of truth for path resolution. When working with validation_engine code:

- Always use `get_project_root()` unless you have explicit reason to target one environment
- The resolver checks `IS_DDEV_PROJECT` environment variable automatically
- Returns `Path` objects for type-safe file operations

### Discovery Pattern

```python
# Use pipeline-api-ast-inventory skill to understand API surface first
task(description="Get utils module structure", 
     prompt="/workspace/.opencode/pipelines/src/opencode_pipelines/validation_engine/utils",
     subagent_type="pipeline-api-ast-inventory")
```

## Integration Examples

### Environment-Aware Configuration Loading
Load configuration files that exist in both host and DDEV environments:

```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

def load_config(config_name: str):
    """Try to load config from current environment, fallback to other."""
    root = WorkspacePathResolver.get_project_root()
    
    # Try in current environment first
    config_path = root / ".opencode" / "config" / f"{config_name}.toml"
    if config_path.exists():
        return config_path
    
    # Fallback to alternative location
    alt_path = WorkspacePathResolver.get_workspace_path(f".opencode/config/{config_name}.toml")
    if alt_path.exists():
        return alt_path
    
    raise FileNotFoundError(f"Config not found: {config_name}")

# Usage
config_file = load_config("validation")
print(f"Using config from: {config_file}")
```

### Cross-Environment File Operations
Copy files between host and DDEV container:

```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver
import shutil

def sync_to_ddev(source_rel_path: str, dest_rel_path: str):
    """Sync a file from host to DDEV container."""
    if WorkspacePathResolver.is_in_ddev():
        # Already in DDEV, copy within container
        src = WorkspacePathResolver.get_ddev_path(source_rel_path)
        dst = WorkspacePathResolver.get_ddev_path(dest_rel_path)
    else:
        # On host, copy to workspace (mounted into DDEV)
        src = WorkspacePathResolver.get_workspace_path(source_rel_path)
        dst = WorkspacePathResolver.get_workspace_path(dest_rel_path)
    
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    print(f"Synced {src} -> {dst}")

# Usage
sync_to_ddev("scripts/my_script.py", "bin/my_script.py")
```

### Path Resolution Utility Class
Create a helper class for your project's path needs:

```python
from pathlib import Path
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

class ProjectPaths:
    """Centralized path management for your project."""
    
    def __init__(self, root: Path | None = None):
        self.root = root or WorkspacePathResolver.get_project_root()
    
    @property
    def src(self) -> Path:
        return self.root / "src"
    
    @property
    def tests(self) -> Path:
        return self.src / "opencode_pipelines" / "tests"
    
    @property
    def config(self) -> Path:
        return self.root / ".opencode" / "config"
    
    @property
    def data(self) -> Path:
        return self.root / ".opencode" / "data"
    
    @property
    def tmp(self) -> Path:
        # Always use workspace/tmp, never /tmp
        return self.root / "tmp"

# Usage in your codebase
paths = ProjectPaths()
test_file = paths.tests / "example_test.py"
config_file = paths.config / "settings.toml"
log_file = paths.tmp / "validation.log"
```

### DDEV Environment Detection Helper
Check environment and configure behavior accordingly:

```python
from opencode_pipelines.validation_engine.utils.path_resolver import WorkspacePathResolver

def get_log_directory() -> Path:
    """Get appropriate log directory based on environment."""
    root = WorkspacePathResolver.get_project_root()
    
    if WorkspacePathResolver.is_in_ddev():
        # In DDEV container - use container's tmp
        return root / "tmp"
    else:
        # On host - use workspace/tmp (which is mounted into DDEV)
        return WorkspacePathResolver.get_workspace_path("tmp")

def get_cache_directory() -> Path:
    """Get cache directory, avoiding DDEV volume mounts."""
    if WorkspacePathResolver.is_in_ddev():
        # In container, use non-volumed location
        import tempfile
        return Path(tempfile.gettempdir()) / "validation_engine"
    else:
        # On host, use workspace cache
        root = WorkspacePathResolver.get_workspace_path("cache")
        root.mkdir(exist_ok=True)
        return root

# Usage
log_dir = get_log_directory()
cache_dir = get_cache_directory()
```