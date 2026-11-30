from collections.abc import Callable
from unittest.mock import MagicMock

from pytest_mock import MockerFixture
from typer.testing import Result


class TestProfileCli:

    def test_profile_lists_profiles_and_marks_current(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        mocker.patch("taskjournal.cli.commands.profile.PROFILE", "")
        cli_manager.list_profiles = mocker.MagicMock(
            return_value=["default", "catalunyamedieval"]
        )
        cli_manager.saved_profile = mocker.MagicMock(return_value="default")

        result = invoke_cli(["profile"])

        assert result.exit_code == 0
        assert "● default" in result.output
        assert "catalunyamedieval" in result.output
        assert "overrides" not in result.output

    def test_profile_notes_env_override(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        mocker.patch("taskjournal.cli.commands.profile.PROFILE", "catalunyamedieval")
        cli_manager.list_profiles = mocker.MagicMock(
            return_value=["default", "catalunyamedieval"]
        )
        cli_manager.saved_profile = mocker.MagicMock(return_value="default")

        result = invoke_cli(["profile"])

        assert "● catalunyamedieval" in result.output
        assert "overrides the saved profile" in result.output

    def test_profile_use_switches(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        cli_manager.use_profile = mocker.MagicMock(return_value="catalunyamedieval")

        result = invoke_cli(["profile", "use", "catalunyamedieval"])

        assert result.exit_code == 0
        cli_manager.use_profile.assert_called_once_with("catalunyamedieval")
        assert "Using profile: catalunyamedieval" in result.output

    def test_profile_use_unknown_exits_with_error(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        cli_manager.use_profile = mocker.MagicMock(
            side_effect=FileNotFoundError("No profile 'nope'")
        )
        err = mocker.patch("taskjournal.cli.commands.profile.logger.error")

        result = invoke_cli(["profile", "use", "nope"])

        assert result.exit_code == 1
        err.assert_called_once()
