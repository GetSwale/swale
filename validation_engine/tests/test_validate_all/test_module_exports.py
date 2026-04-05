def test_init_has_docstring() -> None:
    """AC-01.A: Module has docstring describing its purpose."""
    from opencode_pipelines.validation_engine import __doc__

    assert __doc__ is not None, "Module should have a docstring"
    assert "Validation Engine" in __doc__, (
        "Docstring should mention 'Validation Engine'"
    )


def test_init_has_all_list() -> None:
    """AC-01.A: Module has __all__ list defining public API."""
    from opencode_pipelines.validation_engine import __all__

    assert isinstance(__all__, list), "__all__ should be a list"
    assert len(__all__) > 0, "__all__ should contain at least one export"


def test_all_exports_are_classes() -> None:
    """AC-01.A: All items in __all__ are importable classes."""
    from opencode_pipelines.validation_engine import __all__

    for name in __all__:
        assert not name.startswith("_"), (
            f"Export {name} should not be private (start with _)"
        )


def test_suite_config_importable() -> None:
    """AC-01.B: SuiteConfig can be imported from validation_engine."""
    from opencode_pipelines.validation_engine import SuiteConfig

    assert SuiteConfig is not None


def test_suite_result_importable() -> None:
    """AC-01.B: SuiteResult can be imported from validation_engine."""
    from opencode_pipelines.validation_engine import SuiteResult

    assert SuiteResult is not None


def test_full_suite_validator_importable() -> None:
    """AC-01.B: FullSuiteValidator can be imported from validation_engine."""
    from opencode_pipelines.validation_engine import FullSuiteValidator

    assert FullSuiteValidator is not None


def test_markdown_report_generator_importable() -> None:
    """AC-01.B: MarkdownReportGenerator can be imported from validation_engine."""
    from opencode_pipelines.validation_engine import MarkdownReportGenerator

    assert MarkdownReportGenerator is not None


def test_all_exports_together() -> None:
    """AC-01.B: All exports can be imported together in one statement."""
    from opencode_pipelines.validation_engine import (
        FullSuiteValidator,
        MarkdownReportGenerator,
        SuiteConfig,
        SuiteResult,
    )

    assert all([SuiteConfig, SuiteResult, FullSuiteValidator, MarkdownReportGenerator])


def test_no_private_exports() -> None:
    """AC-01.C: No private symbols (starting with _) are in __all__."""
    from opencode_pipelines.validation_engine import __all__

    private_items = [item for item in __all__ if item.startswith("_")]
    assert len(private_items) == 0, f"Found private items in __all__: {private_items}"


def test_expected_exports_present() -> None:
    """AC-01.C: All expected CLI classes are in __all__."""
    from opencode_pipelines.validation_engine import __all__

    expected = {
        "SuiteConfig",
        "SuiteResult",
        "FullSuiteValidator",
        "MarkdownReportGenerator",
    }
    assert set(__all__) == expected, f"Expected {expected}, got {set(__all__)}"


def test_exports_match_module_attributes() -> None:
    """AC-01.C: Items in __all__ exist as module attributes."""
    import opencode_pipelines.validation_engine as ve
    from opencode_pipelines.validation_engine import __all__

    for name in __all__:
        assert hasattr(ve, name), f"Module missing attribute: {name}"
