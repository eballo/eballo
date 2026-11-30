from datetime import datetime

from taskjournal.commands.tasks import TaskCommands
from taskjournal.models.roadmap import RoadmapItem
from taskjournal.services.roadmap import RoadmapService, short_title


class RoadmapCommands:

    def __init__(self, roadmap: RoadmapService, task_commands: TaskCommands) -> None:
        self.roadmap = roadmap
        self.task_commands = task_commands

    def list_roadmap(
        self,
        include_done: bool = False,
        epic: str | None = None,
        search: str | None = None,
    ) -> list[RoadmapItem]:
        items = self.roadmap.load()
        if not include_done:
            items = [item for item in items if not item.done]
        if epic:
            items = [item for item in items if self._matches_epic(item, epic)]
        if search:
            needle = search.lower()
            items = [
                item
                for item in items
                if needle in item.title.lower() or needle in item.id.lower()
            ]
        return items

    def pick_roadmap_item(self, item_id: str, date: datetime) -> str:
        item = self.roadmap.find(item_id)
        if item is None:
            raise KeyError(f"No roadmap task with id '{item_id}'.")
        if item.done:
            raise ValueError(
                f"Roadmap task {item.id} is already closed ({item.status or 'done'})."
            )

        tag = f"[{item.id}]"
        daily_tasks = self.task_commands.list_tasks_in_daily(date)
        if any(tag in task.description or task.key == item.id for task in daily_tasks):
            raise ValueError(f"Roadmap task {item.id} is already in the daily notes.")

        description = f"{tag} {short_title(item.title)}"
        self.task_commands.add_task_to_daily(date, description)
        return description

    @staticmethod
    def _matches_epic(item: RoadmapItem, epic: str) -> bool:
        wanted = epic.strip().lower()
        prefix = item.id.lower().split(".", 1)[0]
        if wanted == prefix:
            return True
        # A bare number names an epic by id; matching it as text would also hit "Epic 13", "Epic 23"…
        return not wanted.isdigit() and wanted in item.epic.lower()
