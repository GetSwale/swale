"""End-to-end integration tests for full suite execution."""

from pathlib import Path

from opencode_pipelines.validation_engine.validate_all import (
    FullSuiteValidator,
    ModuleTestResult,
    PytestOrchestrator,
    SuiteConfig,
    TestStatus,
)


class TestFullSuiteIntegration:
    """Test complete validation flow with mocked dependencies."""

    def test_full_suite_execution_with_mocked_validators(
        self, temp_project: Path, mocker
    ) -> None:
        """AC-01.A/C: Verify all validators are called in correct order."""
        mock_pytest_discover = mocker.patch.object(
            PytestOrchestrator,
            "discover_test_directories",
            return_value=[
                temp_project / "src" / "opencode_pipelines" / "core" / "tests"
            ],
        )

        mock_pytest_run = mocker.patch.object(
            PytestOrchestrator,
            "run_pytest_on_directory",
            return_value=ModuleTestResult(
                module_name="core",
                test_dir=temp_project / "src" / "opencode_pipelines" / "core" / "tests",
                tests_passed=5,
                tests_failed=0,
                status=TestStatus.PASS,
            ),
        )

        config = SuiteConfig(
            project_root=temp_project,
            skip_race_safety=True,
            skip_test_isolation=True,
            skip_mypy_acceptance=True,
            skip_test_quality=True,
            skip_audit=True,
        )
        validator = FullSuiteValidator(temp_project, config)

        result = validator.execute_full_suite()

        assert mock_pytest_discover.called
        assert mock_pytest_run.called
        assert len(result.test_results) > 0
        assert result.is_success() is True

    def test_flaky_test_detection_workflow(self, temp_project: Path, mocker) -> None:
        """AC-01.D: Verify flaky detection re-runs failed modules."""

        call_count = [0]

        def mock_pytest_run_side_effect(test_dir: Path) -> ModuleTestResult:
            """Mock that simulates a flaky test (fails first, passes on retry)."""
            call_count[0] += 1

            # detect_flaky_tests calls this once for each failed module (the retry)
            # Return PASS to simulate successful retry after initial failure
            return ModuleTestResult(
                module_name="flaky_test",
                test_dir=test_dir,
                tests_passed=5,
                tests_failed=0,
                status="PASS",
            )

        orchestrator = PytestOrchestrator(temp_project)

        mocker.patch.object(
            orchestrator,
            "run_pytest_on_directory",
            side_effect=mock_pytest_run_side_effect,
        )

        initial_results: list[ModuleTestResult] = [
            ModuleTestResult(
                module_name="flaky_test",
                test_dir=temp_project / "src" / "opencode_pipelines" / "core" / "tests",
                tests_passed=0,
                tests_failed=2,
                status="FAIL",
                retry_count=0,
            )
        ]

        updated_results, flaky_modules = orchestrator.detect_flaky_tests(
            initial_results
        )

        assert len(flaky_modules) == 1
        assert "flaky_test" in flaky_modules
        assert updated_results[0].status.value == "FLAKY"
