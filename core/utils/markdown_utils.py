#!/usr/bin/env python3
"""
markdown_utils.py

Utility functions for converting test results to markdown format.
"""

from datetime import datetime


def serialize_results_to_markdown_bullets(
    results: list[dict[str, object]], exit_code: int
) -> str:
    """Convert results to markdown bullets format for validator agent."""
    markdown_lines = [
        "# Test Results Summary",
        "",
        f"**Exit Code:** {exit_code}",
        f"**Timestamp:** {datetime.now().isoformat()}",
        "",
        "## Test Results",
        "",
    ]

    if not results:
        markdown_lines.append("- No test results found.")
        return "\n".join(markdown_lines)

    for result in results:
        markdown_lines.append(f"- **Test:** {result['name']}")
        markdown_lines.append(f"  - State: {result['state']}")
        markdown_lines.append(f"  - Category: {result['category']}")
        markdown_lines.append(f"  - Module: {result['module'] or 'N/A'}")
        markdown_lines.append(f"  - Assertions: {result['assertion_count']}")
        markdown_lines.append(f"  - Status: {result['status']}")
        if result.get("message"):
            markdown_lines.append(f"  - Message: {result['message']}")
        if result.get("line"):
            markdown_lines.append(f"  - Line: {result['line']}")
        markdown_lines.append("")

    return "\n".join(markdown_lines)


def serialize_results_to_markdown_table(
    results: list[dict[str, object]], exit_code: int
) -> str:
    """Convert results to markdown table format for reports."""
    markdown_lines = [
        "# Test Results Summary",
        "",
        f"**Exit Code:** {exit_code}",
        f"**Timestamp:** {datetime.now().isoformat()}",
        "",
        "## Test Results",
        "",
    ]

    if not results:
        markdown_lines.append("No test results found.")
        return "\n".join(markdown_lines)

    # Add a table for results
    markdown_lines.extend(
        [
            "| Test Name | State | Category | Module | Assertions | Status |",
            "|-----------|-------|----------|--------|------------|--------|",
        ]
    )

    for result in results:
        markdown_lines.append(
            f"| {result['name']} | {result['state']} | {result['category']} | {result['module'] or 'N/A'} | {result['assertion_count']} | {result['status']} |"
        )

    return "\n".join(markdown_lines)
