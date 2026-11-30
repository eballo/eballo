from datetime import datetime

from pytest import fixture, raises
from pytest_mock import MockerFixture

from taskjournal.commands.roadmap import RoadmapCommands
from taskjournal.models.roadmap import RoadmapItem
from taskjournal.models.task import Task

ITEMS = [
    RoadmapItem(id="3.1", title="catalunya-gmap: fetch markers", epic="Epic 3 — JS"),
    RoadmapItem(id="13.1", title="Design review", epic="Epic 13 — UX"),
    RoadmapItem(id="13.2", title="Old", epic="Epic 13 — UX", status="✅", done=True),
]


@fixture
def commands(mocker: MockerFixture) -> RoadmapCommands:
    roadmap = mocker.MagicMock()
    roadmap.load.return_value = ITEMS
    roadmap.find.side_effect = lambda item_id: next(
        (i for i in ITEMS if i.id == item_id), None
    )
    tasks = mocker.MagicMock()
    tasks.list_tasks_in_daily.return_value = []
    return RoadmapCommands(roadmap=roadmap, task_commands=tasks)


class TestListRoadmap:

    def test_hides_closed_tasks_by_default(self, commands: RoadmapCommands) -> None:
        assert [i.id for i in commands.list_roadmap()] == ["3.1", "13.1"]
        assert len(commands.list_roadmap(include_done=True)) == 3

    def test_numeric_epic_matches_id_prefix_only(
        self, commands: RoadmapCommands
    ) -> None:
        assert [i.id for i in commands.list_roadmap(epic="3")] == ["3.1"]

    def test_text_epic_and_search_filters(self, commands: RoadmapCommands) -> None:
        assert [i.id for i in commands.list_roadmap(epic="ux")] == ["13.1"]
        assert [i.id for i in commands.list_roadmap(search="GMAP")] == ["3.1"]


class TestPickRoadmapItem:

    def test_adds_tagged_task_to_daily(self, commands: RoadmapCommands) -> None:
        day = datetime(2026, 11, 30)

        description = commands.pick_roadmap_item("3.1", day)

        assert description == "[3.1] catalunya-gmap: fetch markers"
        commands.task_commands.add_task_to_daily.assert_called_once_with(
            day, description
        )

    def test_rejects_unknown_closed_and_duplicate(
        self, commands: RoadmapCommands
    ) -> None:
        day = datetime(2026, 11, 30)
        with raises(KeyError):
            commands.pick_roadmap_item("9.9", day)
        with raises(ValueError, match="already closed"):
            commands.pick_roadmap_item("13.2", day)

        commands.task_commands.list_tasks_in_daily.return_value = [
            Task(id="1", description="[13.1] Design review")
        ]
        with raises(ValueError, match="already in the daily notes"):
            commands.pick_roadmap_item("13.1", day)
        commands.task_commands.add_task_to_daily.assert_not_called()
