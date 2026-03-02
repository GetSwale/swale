# QA Pipeline Documentation

## Overview

The QA Pipeline automates testing of PHP classes in Drupal modules using a multi-agent approach. It analyzes source files, generates test plans, implements tests, and validates results through iterative loops.

## Quick Start

```bash
# Run the QA pipeline on a specific file
ddev oc-run web/modules/custom/your_module/src/Service/YourClass.php

# Or export them separately
export QA_UNIT_LOG_OVERRIDE=/path/to/phpunit-unit.log
export QA_KERNEL_LOG_OVERRIDE=/path/to/phpunit-kernel.log
ddev oc-run web/modules/custom/your_module/src/Service/YourClass.php
```

### Example: Evaluating a Previous Test Run

To evaluate logs from a previous test run without re-running tests:

```bash
# Find your previous run directory
ls .opencode/data/qa/runs/web/modules/custom/qa_pipe_test/src/Service/Adder/

# Point to the existing logs
ddev oc-run \
  -e QA_UNIT_LOG_OVERRIDE=.opencode/data/qa/runs/web/modules/custom/qa_pipe_test/src/Service/Adder/20260301-192835/phpunit-unit.log \
  -e QA_KERNEL_LOG_OVERRIDE=.opencode/data/qa/runs/web/modules/custom/qa_pipe_test/src/Service/Adder/20260301-192835/phpunit-kernel.log \
  web/modules/custom/qa_pipe_test/src/Service/Adder.php
```

### Log Format Support

The evaluate step now supports both PHPUnit log formats:

**Traditional format (with errors):**
```
Tests: 9, Assertions: 27, Errors: 2, Time: 0.5s
```

**Success format (all tests pass):**
```
OK (2 tests, 3 assertions)
```

### Implementation Details

- Environment variables are read in `orchestrate_file.py` during context setup
- Values are stored in `context.data["unit_log_override"]` and `context.data["kernel_log_override"]`
- The evaluate step checks these values before defaulting to standard log paths in the run directory
- If override is not set, behavior defaults to reading from `{run_dir}/phpunit-{unit,kernel}.log`

## Architecture

### Agent Roles

- **QA Planner**: Analyzes source code and creates testing plans
- **QA Reviewer**: Critiques and validates test coverage
- **QA Implementer**: Writes PHPUnit test cases
- **QA Validator**: Reconciles test results with the plan

### File Structure

```
src/opencode_pipelines/qa/
├── agents/           # AI agent definitions (YAML frontmatter)
├── steps/            # Pipeline step implementations
│   ├── analyze.py
│   ├── evaluate.py
│   ├── implementer.py
│   ├── run_tests.py
│   └── validate.py
├── tests/            # Unit tests for pipeline components
├── utils/            # Shared utilities
├── orchestrate.py    # CLI entry point
├── orchestrate_file.py # File-based orchestration logic
└── pipeline.py       # Pipeline definition and step registration
```

## Testing

Run the QA pipeline tests:

```bash
ddev exec pip3 install pytest --break-system-packages
ddev exec python3 -m pytest .opencode/pipelines/src/opencode_pipelines/qa/tests/ -v
```

## Configuration Options

| Option | Description | Default |
|--------|-------------|---------|
| `--max-strategic-loops` | Maximum re-planning cycles | 3 |
| `--max-tactical-retries` | Maximum test fix attempts per loop | 3 |
| `--start-at` | Resume from specific step (slug or number) | None (beginning) |
| `--force` | Skip pre-checks and run anyway | False |

## Troubleshooting

### Pipeline Stuck in Loop

Check the testing plan for validation status:
```bash
cat .opencode/data/qa/runs/{run_dir}/{module}.testing-plan.md
```

Look for `implementation_status:` or `validation_status:` fields.

### Test Logs Not Found

Ensure PHPUnit is configured to write logs to the run directory. The pipeline expects:
- `{run_dir}/phpunit-unit.log`
- `{run_dir}/phpunit-kernel.log`
- `{run_dir}/tests.exitcode`

Use log overrides if tests are written elsewhere.

### PHPStan or Coding Standard Errors

Run linting before executing the pipeline:
```bash
ddev exec vendor/bin/phpcs --standard=Drupal,DrupalPractice web/modules/custom/your_module/src/
ddev phpstan --level 9
```