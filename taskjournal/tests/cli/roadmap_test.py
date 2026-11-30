from collections.abc import Callable
from unittest.mock import MagicMock

from pytest_mock import MockerFixture
from typer.testing import Result

from taskjournal.models.roadmap import RoadmapItem


class TestRoadmapCli:

    def test_roadmap_lists_pending_tasks(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        cli_manager.list_roadmap = mocker.MagicMock(
            return_value=[
                RoadmapItem(
                    id="18.7",
                    title="CSS audit",
                    epic="Epic 18 — CSS",
                    priority="🟡 Mitjana",
                )
            ]
        )

        result = invoke_cli(["roadmap", "--epic", "18"])

        assert result.exit_code == 0
        cli_manager.list_roadmap.assert_called_once_with(
            include_done=False, epic="18", search=None
        )
        assert "18.7" in result.output
        assert "1 task(s)" in result.output

    def test_roadmap_without_file_exits_with_error(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        cli_manager.list_roadmap = mocker.MagicMock(
            side_effect=ValueError("ROADMAP_FILE is not configured.")
        )
        err = mocker.patch("taskjournal.cli.commands.roadmap.logger.error")

        result = invoke_cli(["roadmap"])

        assert result.exit_code == 1
        err.assert_called_once()

    def test_pick_adds_task(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        cli_manager.pick_roadmap_item = mocker.MagicMock(
            return_value="[18.7] CSS audit"
        )

        result = invoke_cli(["roadmap", "pick", "18.7"])

        assert result.exit_code == 0
        assert cli_manager.pick_roadmap_item.call_args[0][0] == "18.7"
        assert "Added: [18.7] CSS audit" in result.output

    def test_pick_without_daily_notes_suggests_daily_start(
        self,
        mocker: MockerFixture,
        cli_manager: MagicMock,
        invoke_cli: Callable[[list[str]], Result],
    ) -> None:
        cli_manager.pick_roadmap_item = mocker.MagicMock(
            side_effect=FileNotFoundError("No daily notes for 2026-11-30")
        )
        err = mocker.patch("taskjournal.cli.commands.roadmap.logger.error")

        result = invoke_cli(["roadmap", "pick", "18.7"])

        assert result.exit_code == 1
        assert "wk daily start" in err.call_args[0][0]
