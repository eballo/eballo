from os.path import exists
from re import compile as re_compile, sub

from taskjournal.models.roadmap import RoadmapItem
from taskjournal.services.base import BaseService, HealthCheckResult, ServiceStatus

_ID_HEADERS = {"#", "ID"}
_TITLE_HEADERS = {"Tasca", "Task"}
_STATUS_HEADERS = {"Estat", "Status"}
_PRIORITY_HEADERS = {"Prioritat", "Priority"}
# ✅ done, ❌/💤/🗑️ discarded or parked, ➡️ moved elsewhere: none of them is work left to pick.
_CLOSED_MARKS = ("✅", "❌", "💤", "🗑", "➡")
_EPIC_DONE = re_compile(r"^\*\*(Estat|Status):\*\*\s*✅")
_CHECKBOX_ID = re_compile(r"^\[([ xX~-])\]\s*(\S+)$")
_SEPARATOR = re_compile(r"^\|[\s|:-]+\|?$")
# "- ⏳ **35.7** Decisions obertes: …" — the bullet form some epics use instead of a table.
_BULLET_TASK = re_compile(
    r"^-\s+(\S+)\s+\*\*([0-9A-Za-z]+(?:\.[0-9A-Za-z]+)+)\*\*\s*(.*)$"
)
_SHORT_TITLE_MAX = 100
# A lead-in like "**catalunya-gmap**: …" is a label, not the task, so only cut
# at the first clause when what is left still says something.
_SHORT_TITLE_MIN_CLAUSE = 30


def short_title(title: str, max_length: int = _SHORT_TITLE_MAX) -> str:
    """First clause of a roadmap task, small enough for a daily-note line."""
    text = sub(r"\*+|`", "", title).strip()
    text = sub(r"^\(\d{1,2}/\d{1,2}/\d{4}\)\s*", "", text)
    for separator in (" — ", ". ", "; ", ": "):
        head = text.split(separator, 1)[0]
        if _SHORT_TITLE_MIN_CLAUSE <= len(head) < len(text):
            text = head
            break
    if len(text) > max_length:
        text = text[: max_length - 1].rstrip() + "…"
    return text


class RoadmapService(BaseService):
    """Reads tasks from a markdown roadmap whose epics hold `| # | Tasca | … | Estat |` tables."""

    def __init__(self, roadmap_file: str) -> None:
        self.roadmap_file = roadmap_file

    @property
    def name(self) -> str:
        return "Roadmap"

    def health_check(self) -> HealthCheckResult:
        if not self.roadmap_file:
            return HealthCheckResult(
                ServiceStatus.UNCONFIGURED, "ROADMAP_FILE not configured"
            )
        if not exists(self.roadmap_file):
            return HealthCheckResult(
                ServiceStatus.ERROR, f"Not found: {self.roadmap_file}"
            )
        pending = sum(1 for item in self.load() if not item.done)
        return HealthCheckResult(
            ServiceStatus.OK, f"{pending} pending tasks in {self.roadmap_file}"
        )

    def load(self) -> list[RoadmapItem]:
        if not self.roadmap_file:
            raise ValueError("ROADMAP_FILE is not configured.")
        with open(self.roadmap_file, encoding="utf-8") as f:
            return self.parse(f.read().splitlines())

    def find(self, item_id: str) -> RoadmapItem | None:
        wanted = item_id.strip().lower()
        return next((item for item in self.load() if item.id.lower() == wanted), None)

    @staticmethod
    def parse(lines: list[str]) -> list[RoadmapItem]:
        items: list[RoadmapItem] = []
        epic = ""
        epic_done = False
        header: list[str] | None = None

        for raw in lines:
            line = raw.strip()
            if line.startswith("## "):
                epic, epic_done, header = line[3:].strip(), False, None
                continue
            if _EPIC_DONE.match(line):
                epic_done = True
                continue
            if not line.startswith("|"):
                header = None
                bullet = _BULLET_TASK.match(line)
                if bullet:
                    mark, item_id, title = bullet.groups()
                    done = mark.startswith(_CLOSED_MARKS)
                    items.append(
                        RoadmapItem(
                            id=item_id, title=title, epic=epic, status=mark, done=done
                        )
                    )
                continue

            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if cells and cells[0] in _ID_HEADERS and _TITLE_HEADERS & set(cells):
                header = cells
                continue
            if header is None or _SEPARATOR.match(line) or len(cells) < len(header):
                continue

            items.append(RoadmapService._row_to_item(header, cells, epic, epic_done))
        return items

    @staticmethod
    def _row_to_item(
        header: list[str], cells: list[str], epic: str, epic_done: bool
    ) -> RoadmapItem:
        def column(names: set[str]) -> str:
            index = next((i for i, h in enumerate(header) if h in names), None)
            return cells[index] if index is not None else ""

        item_id = cells[0]
        checked = False
        checkbox = _CHECKBOX_ID.match(item_id)
        if checkbox:
            checked = checkbox.group(1) in "xX"
            item_id = checkbox.group(2)

        status = column(_STATUS_HEADERS)
        # A row's own status wins; the epic's "Estat: ✅" only closes rows that have none.
        done = (
            checked or status.startswith(_CLOSED_MARKS)
            if status or checked
            else epic_done
        )
        return RoadmapItem(
            id=item_id,
            title=column(_TITLE_HEADERS),
            epic=epic,
            status=status,
            priority=column(_PRIORITY_HEADERS),
            done=done,
        )
