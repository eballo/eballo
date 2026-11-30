from dataclasses import dataclass


@dataclass(frozen=True)
class RoadmapItem:
    id: str
    title: str
    epic: str
    status: str = ""
    priority: str = ""
    done: bool = False
