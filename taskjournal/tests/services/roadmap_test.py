from pathlib import Path
from textwrap import dedent

from pytest import raises

from taskjournal.services.base import ServiceStatus
from taskjournal.services.roadmap import RoadmapService, short_title

ROADMAP = dedent("""\
    # Roadmap

    ## Epic 1 — Markers

    **Estat:** ✅ Completat

    | # | Tasca | Fitxer | Est. |
    |---|-------|--------|------|
    | 1.1 | New markers file | `inc/map.php` | 2 h |

    ## Epic 2 — Maps

    | # | Tasca | Prioritat | Estat |
    |---|-------|-----------|-------|
    | 2.1 | **catalunya-omap**: read markers via fetch | 🔴 Alta | ⏳ |
    | 2.2 | Drop old file | 🟢 Baixa | ✅ (1/10/2026) |
    | 2.3 | Old idea | 🟢 Baixa | ❌ Descartada |
    | 2.4 | Parked idea | 🟢 Baixa | 💤 Descartada |

    ## Epic 3 — Instagram

    | ID | Tasca | Est. |
    |---|---|---|
    | [x] 3.A.1 | Packaging | 15 min |
    | [ ] 3.A.2 | CLI | 10 min |

    ## Epic 4 — Done epic with a leftover

    **Estat:** ✅ Fet

    | # | Tasca | Estat |
    |---|-------|-------|
    | 4.1 | Still owed by the author | ⏳ Teu |

    - [ ] Loose checkbox items are not roadmap tasks

    ## Epic 5 — Bullets

    - ✅ **5.1** Done already.
    - ⏳ **5.2** **Measure the limits**: connections and processes
    - ➡️ **5.3** Moved to another epic
    - ⏳ Not a task without an id
    """).splitlines()


class TestParse:

    def test_reads_every_table_row_with_its_epic(self) -> None:
        items = RoadmapService.parse(ROADMAP)

        assert [i.id for i in items] == [
            "1.1",
            "2.1",
            "2.2",
            "2.3",
            "2.4",
            "3.A.1",
            "3.A.2",
            "4.1",
            "5.1",
            "5.2",
            "5.3",
        ]
        assert items[1].epic == "Epic 2 — Maps"
        assert items[1].priority == "🔴 Alta"

    def test_open_items_are_the_ones_left_to_pick(self) -> None:
        pending = [i.id for i in RoadmapService.parse(ROADMAP) if not i.done]

        assert pending == ["2.1", "3.A.2", "4.1", "5.2"]

    def test_row_without_status_follows_its_epic(self) -> None:
        item = RoadmapService.parse(ROADMAP)[0]

        assert item.done is True
        assert item.status == ""

    def test_bullet_task_keeps_its_mark_as_status(self) -> None:
        item = next(i for i in RoadmapService.parse(ROADMAP) if i.id == "5.2")

        assert item.status == "⏳"
        assert item.epic == "Epic 5 — Bullets"
        assert (
            short_title(item.title) == "Measure the limits: connections and processes"
        )


class TestShortTitle:

    def test_keeps_lead_in_label_with_its_task(self) -> None:
        assert (
            short_title("**catalunya-omap**: read markers via fetch")
            == "catalunya-omap: read markers via fetch"
        )

    def test_cuts_at_first_meaningful_clause(self) -> None:
        title = (
            "Auditoria de CSS mort amb coverage de Chrome — portada, fitxa i llistat"
        )

        assert short_title(title) == "Auditoria de CSS mort amb coverage de Chrome"

    def test_drops_italics_and_leading_date(self) -> None:
        assert (
            short_title("*(22/11/2026)* **Second incident** on the 21st")
            == "Second incident on the 21st"
        )

    def test_truncates_long_titles(self) -> None:
        assert short_title("x" * 200, max_length=10) == "xxxxxxxxx…"


class TestService:

    def test_find_is_case_insensitive(self, tmp_path: Path) -> None:
        roadmap = tmp_path / "roadmap.md"
        roadmap.write_text("\n".join(ROADMAP), encoding="utf-8")
        service = RoadmapService(str(roadmap))

        item = service.find("3.a.2")

        assert item is not None
        assert item.title == "CLI"
        assert service.find("9.9") is None

    def test_load_without_file_configured_raises(self) -> None:
        with raises(ValueError):
            RoadmapService("").load()

    def test_health_check_reports_pending_count(self, tmp_path: Path) -> None:
        roadmap = tmp_path / "roadmap.md"
        roadmap.write_text("\n".join(ROADMAP), encoding="utf-8")

        result = RoadmapService(str(roadmap)).health_check()

        assert result.status == ServiceStatus.OK
        assert result.message.startswith("4 pending")

    def test_health_check_unconfigured_and_missing(self, tmp_path: Path) -> None:
        assert RoadmapService("").health_check().status == ServiceStatus.UNCONFIGURED
        assert (
            RoadmapService(str(tmp_path / "nope.md")).health_check().status
            == ServiceStatus.ERROR
        )
