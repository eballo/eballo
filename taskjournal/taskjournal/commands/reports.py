from datetime import datetime, timedelta
from os import makedirs, listdir
from os.path import exists, join
from pathlib import Path
from re import compile as re_compile, Pattern
from typing import Any

from jinja2 import Template

from taskjournal.config import (
    TEMPLATE_FORMAT,
    BASE_DIR,
    WEEK_SUMMARY_TEMPLATE,
    RETRO_TEMPLATE,
    HALF_YEAR_REVIEW_TEMPLATE,
    MONTH_REVIEW_TEMPLATE,
    QUARTER_REVIEW_TEMPLATE,
    YEAR_REVIEW_TEMPLATE,
    ONE_ON_ONE_TEMPLATE,
)
from taskjournal.models.task import Status, Task
from taskjournal.services.ai.base import AIService
from taskjournal.services.file import FileService
from taskjournal.services.calendar.fireman import FiremanService
from taskjournal.services.integrations.github import GithubService
from taskjournal.services.integrations.jira import JiraService
from taskjournal.services.logger import console, logger
from taskjournal.services.parser import DailyParserService
from taskjournal.services.task_manager import TaskManager
from taskjournal.services.time import TimeService
from taskjournal.services.calendar.working_days import WorkingDaysService
from taskjournal.services.utils import FormatUtils

# Most-advanced status first, so the weekly ticket rollup reads as progress.
_TICKET_STATUS_ORDER: list[Status] = [
    Status.DONE,
    Status.CODE_REVIEW,
    Status.IN_PROGRESS,
    Status.BLOCKED,
    Status.TODO,
]


class ReportCommands:

    def __init__(
        self,
        jira: JiraService,
        github: GithubService,
        ai_service: AIService,
        parser: DailyParserService,
        file_service: FileService,
        time_service: TimeService,
        debug: bool = False,
        holidays_enabled: bool = True,
        fireman_enabled: bool = True,
    ) -> None:
        self.debug = debug
        self.holidays_enabled = holidays_enabled
        self.fireman_enabled = fireman_enabled
        self.jira = jira
        self.github = github
        self.ai_service = ai_service
        self.parser = parser
        self.file_service = file_service
        self.time_service = time_service

    def _working_days(self, year: int) -> WorkingDaysService:
        return WorkingDaysService(
            year=year,
            parser=self.parser,
            debug=self.debug,
            holidays_enabled=self.holidays_enabled,
        )

    def _get_week_folder(self, date: datetime) -> str:
        week_folder = self.file_service.get_week_folder(BASE_DIR, date)
        makedirs(week_folder, exist_ok=True)
        return week_folder

    def _note_issues(self, file_path: str) -> list[str]:
        issues: list[str] = []
        try:
            lines = self.file_service.get_lines(file_path)
            self.time_service.get_start_time(lines)
        except (ValueError, FileNotFoundError):
            issues.append("missing start time")
        if not self.file_service.check_finalized_in_file(file_path):
            issues.append("missing end time")
        note = self.parser.parse(file_path)
        if note and not note.time_spent.strip():
            issues.append("missing time spent")
        if note and not any(line.strip() for line in note.summary):
            issues.append("missing summary")
        return issues

    def _warn_incomplete_week_notes(self, week_date: datetime, week_folder: str) -> None:
        start_of_week = week_date - timedelta(days=week_date.weekday())
        incomplete: list[str] = []

        for i in range(5):
            day = start_of_week + timedelta(days=i)
            daily_file = join(week_folder, self.time_service.get_daily_notes_name(day))
            if not exists(daily_file):
                continue
            issues = self._note_issues(daily_file)
            if issues:
                incomplete.append(f"{day.strftime('%Y-%m-%d')}: {', '.join(issues)}")

        if incomplete:
            logger.warning("Week report generated with incomplete notes:")
            for line in incomplete:
                logger.warning(f"  ⚠  {line}")

    async def create_week_summary(
        self, custom_date: datetime, tickets: bool = False, compare: bool = False
    ) -> None:
        week_folder = self._get_week_folder(custom_date)
        summary_file = join(week_folder, f"week-summary.{TEMPLATE_FORMAT}")
        week_summary_content = self.file_service.load_template(WEEK_SUMMARY_TEMPLATE)

        self._warn_incomplete_week_notes(custom_date, week_folder)

        working_days_service = self._working_days(custom_date.year)
        stats = working_days_service.get_week_stats(custom_date, week_folder)

        is_fireman_week = FiremanService(custom_date, enabled=self.fireman_enabled).is_fireman_week()
        total_hours, total_minutes = self.time_service.seconds_to_hours_minutes(stats["total_time_seconds"])

        summary = []
        for file_name in sorted(listdir(week_folder)):
            if file_name.endswith(f"-DailyNotes.{TEMPLATE_FORMAT}"):
                daily_file_path = join(week_folder, file_name)
                summary.append(self.file_service.get_summary_from_daily_notes(daily_file_path))

        summary_ai = await self.ai_service.summarize(summary, stats=stats, is_fireman_week=is_fireman_week)

        week_summary_content = Template(week_summary_content).render(
            start_date=stats["start_date"].strftime("%Y-%m-%d"),
            end_date=stats["end_date"].strftime("%Y-%m-%d"),
            total_time=f" {total_hours} hours and {total_minutes} minutes",
            total_worked_days=str(stats["total_worked_days"]),
            vacation_days=str(stats["vacation_days"]),
            days_at_office=str(stats["days_at_office"]),
            days_at_home=str(stats["days_at_home"]),
            is_fireman_week="Yes" if is_fireman_week else "No",
            summary=summary_ai,
            tickets=self._collect_week_tickets(week_folder) if tickets else "",
            comparison=(
                self._compare_previous_week(custom_date, week_folder, stats)
                if compare
                else ""
            ),
        )

        self.file_service.write_to_file(summary_file, week_summary_content)
        console.print(f"[green]✓[/green] Week summary created: {summary_file}")

    def _count_done_tasks(self, week_folder: str) -> int:
        count = 0
        for file_name in sorted(listdir(week_folder)):
            if not file_name.endswith(f"-DailyNotes.{TEMPLATE_FORMAT}"):
                continue
            note = self.parser.parse(join(week_folder, file_name))
            if note is None:
                continue
            count += sum(
                1
                for task in [*note.planned_tasks, *note.code_review_tasks]
                if task.status == Status.DONE
            )
        return count

    def _compare_previous_week(
        self, custom_date: datetime, week_folder: str, stats: dict[str, Any]
    ) -> str:
        prev_date = custom_date - timedelta(days=7)
        prev_folder = self.file_service.get_week_folder(BASE_DIR, prev_date)
        if not exists(prev_folder):
            return ""

        prev_stats = self._working_days(prev_date.year).get_week_stats(prev_date, prev_folder)
        if prev_stats["total_worked_days"] == 0:
            return ""

        cur_secs = int(stats["total_time_seconds"])
        prev_secs = int(prev_stats["total_time_seconds"])
        cur_h, cur_m = self.time_service.seconds_to_hours_minutes(cur_secs)
        prev_h, prev_m = self.time_service.seconds_to_hours_minutes(prev_secs)

        cur_done = self._count_done_tasks(week_folder)
        prev_done = self._count_done_tasks(prev_folder)

        lines = [
            f"Previous week: {prev_stats['start_date'].strftime('%Y-%m-%d')} – "
            f"{prev_stats['end_date'].strftime('%Y-%m-%d')}",
            "",
            f"Time worked:    {prev_h}h {prev_m:02d}m → {cur_h}h {cur_m:02d}m  "
            f"{self._delta_time(cur_secs, prev_secs)}",
            f"Worked days:    {prev_stats['total_worked_days']} → "
            f"{stats['total_worked_days']}  "
            f"{self._delta_int(int(stats['total_worked_days']), int(prev_stats['total_worked_days']))}",
            f"Days at office: {prev_stats['days_at_office']} → {stats['days_at_office']}",
            f"Days at home:   {prev_stats['days_at_home']} → {stats['days_at_home']}",
            f"Tasks done:     {prev_done} → {cur_done}  "
            f"{self._delta_int(cur_done, prev_done)}",
        ]
        return "\n".join(lines)

    def _delta_time(self, current: int, previous: int) -> str:
        diff = current - previous
        if diff == 0:
            return "(±0)"
        hours, minutes = self.time_service.seconds_to_hours_minutes(abs(diff))
        sign = "+" if diff > 0 else "-"
        return f"({sign}{hours}h {minutes:02d}m)"

    @staticmethod
    def _delta_int(current: int, previous: int) -> str:
        diff = current - previous
        if diff == 0:
            return "(±0)"
        return f"({diff:+d})"

    # A ticket carried across several days appears once per day; the last note
    # wins so the report shows where the ticket ended the week.
    def _collect_week_tickets(self, week_folder: str) -> str:
        latest_by_key: dict[str, Task] = {}
        for file_name in sorted(listdir(week_folder)):
            if not file_name.endswith(f"-DailyNotes.{TEMPLATE_FORMAT}"):
                continue
            note = self.parser.parse(join(week_folder, file_name))
            if note is None:
                continue
            for task in [*note.planned_tasks, *note.code_review_tasks]:
                if task.key:
                    latest_by_key[task.key] = task

        if not latest_by_key:
            return ""

        grouped: dict[Status, list[Task]] = {}
        for task in latest_by_key.values():
            grouped.setdefault(task.status, []).append(task)

        blocks: list[str] = []
        for status in _TICKET_STATUS_ORDER:
            group = sorted(grouped.get(status, []), key=lambda t: t.key or "")
            if not group:
                continue
            lines = [f"{status.value} ({len(group)})"]
            for task in group:
                link = f" → {task.link}" if task.link else ""
                lines.append(f"  - [{task.key}] {task.description.strip()}{link}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)

    async def recreate_week_summaries(self, start_date: datetime, end_date: datetime) -> None:
        current_date = start_date - timedelta(days=start_date.weekday())
        while current_date <= end_date:
            console.print(f"  Recreating week summary for week starting {current_date.strftime('%Y-%m-%d')}...")
            await self.create_week_summary(current_date)
            current_date += timedelta(days=7)

    async def create_half_year_review(self, custom_date: datetime) -> None:
        week_folder = self._get_week_folder(custom_date)
        half_year_review_file = join(week_folder, f"half-year.{TEMPLATE_FORMAT}")
        half_year_content = self.file_service.load_template(HALF_YEAR_REVIEW_TEMPLATE)

        tasks = await self.jira.get_current_tasks_assigned_to_me_last_6_months()
        epics = TaskManager.get_unique_epics(tasks)

        async with self.github:
            github_contributions = await self.github.get_contributions_last_6_months()

        half_year_content = Template(half_year_content).render(
            total_tasks=str(len(tasks)),
            total_epics=str(len(epics)),
            github_contributions=str(github_contributions),
            tasks="\n".join(f"{task}" for task in tasks),
            epics="\n".join(f"{epic}" for epic in epics),
        )

        self.file_service.write_to_file(half_year_review_file, half_year_content)
        console.print(f"[green]✓[/green] Half year review created: {half_year_review_file}")

    async def create_month_review(self, custom_date: datetime) -> None:
        week_folder = self._get_week_folder(custom_date)
        month_review_file = join(week_folder, f"month.{TEMPLATE_FORMAT}")
        month_content = self.file_service.load_template(MONTH_REVIEW_TEMPLATE)

        working_days_service = self._working_days(custom_date.year)
        stats = working_days_service.get_month_stats(custom_date, str(BASE_DIR))

        tasks = await self.jira.get_current_tasks_assigned_to_me_last_month()
        epics = TaskManager.get_unique_epics(tasks)

        async with self.github:
            github_contributions = await self.github.get_contributions_last_month()

        summary = await self.ai_service.summarize(
            stats["daily_summaries"], stats=stats, is_fireman_week=False, period="monthly"
        )

        total_hours, total_minutes = self.time_service.seconds_to_hours_minutes(stats["total_time_seconds"])
        total_time_str = f"{total_hours}h {total_minutes}m"

        month_content = Template(month_content).render(
            start_date=stats["start_date"].strftime("%Y-%m-%d"),
            end_date=stats["end_date"].strftime("%Y-%m-%d"),
            total_time=total_time_str,
            total_worked_days=str(stats["total_worked_days"]),
            vacation_days=str(stats["vacation_days"]),
            days_at_office=str(stats["days_at_office"]),
            days_at_home=str(stats["days_at_home"]),
            total_tasks=str(len(tasks)),
            total_epics=str(len(epics)),
            github_contributions=str(github_contributions),
            epics="\n".join(f"{epic}" for epic in epics),
            summary=summary,
        )

        self.file_service.write_to_file(month_review_file, month_content)
        console.print(f"[green]✓[/green] Month review created: {month_review_file}")

    async def create_quarter_review(self, custom_date: datetime) -> None:
        week_folder = self._get_week_folder(custom_date)
        quarter_review_file = join(week_folder, f"quarter.{TEMPLATE_FORMAT}")
        quarter_content = self.file_service.load_template(QUARTER_REVIEW_TEMPLATE)

        working_days_service = self._working_days(custom_date.year)
        stats = working_days_service.get_quarter_stats(custom_date, str(BASE_DIR))

        tasks = await self.jira.get_current_tasks_assigned_to_me_last_quarter()
        epics = TaskManager.get_unique_epics(tasks)

        async with self.github:
            github_contributions = await self.github.get_contributions_last_quarter()

        summary = await self.ai_service.summarize(
            stats["daily_summaries"], stats=stats, is_fireman_week=False, period="quarterly"
        )

        total_hours, total_minutes = self.time_service.seconds_to_hours_minutes(stats["total_time_seconds"])
        total_time_str = f"{total_hours}h {total_minutes}m"

        quarter_content = Template(quarter_content).render(
            quarter_num=str(stats["quarter_num"]),
            year=str(stats["year"]),
            start_date=stats["start_date"].strftime("%Y-%m-%d"),
            end_date=stats["end_date"].strftime("%Y-%m-%d"),
            total_time=total_time_str,
            total_worked_days=str(stats["total_worked_days"]),
            vacation_days=str(stats["vacation_days"]),
            days_at_office=str(stats["days_at_office"]),
            days_at_home=str(stats["days_at_home"]),
            total_tasks=str(len(tasks)),
            total_epics=str(len(epics)),
            github_contributions=github_contributions,
            epics="\n".join(f"{epic}" for epic in epics),
            summary=summary,
        )

        self.file_service.write_to_file(quarter_review_file, quarter_content)
        console.print(f"[green]✓[/green] Quarter review created: {quarter_review_file}")

    async def create_year_review(self, custom_date: datetime) -> None:
        week_folder = self._get_week_folder(custom_date)
        year_review_file = join(week_folder, f"year.{TEMPLATE_FORMAT}")
        year_content = self.file_service.load_template(YEAR_REVIEW_TEMPLATE)

        year = custom_date.year
        working_days_service = self._working_days(year)
        stats = working_days_service.get_year_stats(year, str(BASE_DIR))

        tasks = await self.jira.get_current_tasks_assigned_to_me_last_year()
        epics = TaskManager.get_unique_epics(tasks)

        async with self.github:
            github_contributions = await self.github.get_contributions_last_year()

        summary = await self.ai_service.summarize(
            stats["daily_summaries"], stats=stats, is_fireman_week=False, period="yearly"
        )

        total_hours, total_minutes = self.time_service.seconds_to_hours_minutes(stats["total_time_seconds"])
        total_time_str = f"{total_hours}h {total_minutes}m"

        year_content = Template(year_content).render(
            year=str(year),
            start_date=stats["start_date"].strftime("%Y-%m-%d"),
            end_date=stats["end_date"].strftime("%Y-%m-%d"),
            total_time=total_time_str,
            total_worked_days=str(stats["total_worked_days"]),
            vacation_days=str(stats["vacation_days"]),
            days_at_office=str(stats["days_at_office"]),
            days_at_home=str(stats["days_at_home"]),
            total_tasks=str(len(tasks)),
            total_epics=str(len(epics)),
            github_contributions=github_contributions,
            epics="\n".join(f"{epic}" for epic in epics),
            summary=summary,
        )

        self.file_service.write_to_file(year_review_file, year_content)
        console.print(f"[green]✓[/green] Year review created: {year_review_file}")

    def compare_periods(self, period: str, year: int) -> list[dict[str, object]]:
        """Return stats for each month or quarter in the given year for side-by-side display."""
        working_days_service = self._working_days(year)
        results: list[dict[str, object]] = []

        if period == "quarter":
            for q in range(1, 5):
                anchor = datetime(year, (q - 1) * 3 + 1, 15)
                stats = working_days_service.get_quarter_stats(anchor, str(BASE_DIR))
                results.append({
                    "label": f"Q{q} {year}",
                    "total_worked_days": stats["total_worked_days"],
                    "vacation_days": stats["vacation_days"],
                    "days_at_office": stats["days_at_office"],
                    "days_at_home": stats["days_at_home"],
                    "total_time_seconds": stats["total_time_seconds"],
                })
        else:
            for month in range(1, 13):
                anchor = datetime(year, month, 15)
                stats = working_days_service.get_month_stats(anchor, str(BASE_DIR))
                results.append({
                    "label": anchor.strftime("%b %Y"),
                    "total_worked_days": stats["total_worked_days"],
                    "vacation_days": stats["vacation_days"],
                    "days_at_office": stats["days_at_office"],
                    "days_at_home": stats["days_at_home"],
                    "total_time_seconds": stats["total_time_seconds"],
                })

        return results

    def create_retro(self, custom_date: datetime) -> None:
        week_folder = self._get_week_folder(custom_date)
        retro_file = join(week_folder, f"retro.{TEMPLATE_FORMAT}")

        if not exists(retro_file):
            template_content = self.file_service.load_template(RETRO_TEMPLATE)
            sprint = self.jira.get_active_sprint()
            sprint_name = sprint.name if sprint else "No active sprint"
            template_content = Template(template_content).render(sprint_name=sprint_name)
            self.file_service.write_to_file(retro_file, template_content)
            console.print(f"[green]✓[/green] Retro file created: {retro_file}")

    def create_one_on_one(self, custom_date: datetime, person_name: str = "") -> None:
        one_one_one_file_name = self.time_service.get_1on1_name(custom_date)
        one_one_one_file = join(BASE_DIR, f"{custom_date.year}/1on1s/{one_one_one_file_name}")

        if not exists(one_one_one_file):
            makedirs(str(Path(one_one_one_file).parent), exist_ok=True)
            template_content = self.file_service.load_template(ONE_ON_ONE_TEMPLATE)
            rendered = Template(template_content).render(
                date=custom_date.strftime("%Y-%m-%d"),
                person_name=person_name,
            )
            self.file_service.write_to_file(one_one_one_file, rendered)
            console.print(f"[green]✓[/green] 1on1 file created: {one_one_one_file}")

    def add_topic_to_one_on_one(self, date: datetime, topic: str) -> None:
        self.create_one_on_one(date)
        file_path = join(str(BASE_DIR), f"{date.year}/1on1s/{self.time_service.get_1on1_name(date)}")

        lines = self.file_service.get_lines(file_path)
        bullet_rx: Pattern[str] = re_compile(r"^-\s+")

        in_proposal = False
        last_bullet_idx = -1
        section_header_idx = -1

        for i, raw in enumerate(lines):
            stripped = raw.strip()
            if stripped.startswith("#"):
                in_proposal = "Proposal" in stripped or "topic" in stripped.lower()
                if in_proposal:
                    section_header_idx = i
                elif in_proposal:
                    in_proposal = False
            elif in_proposal and bullet_rx.match(stripped):
                last_bullet_idx = i

        insert_at = last_bullet_idx if last_bullet_idx != -1 else section_header_idx
        if insert_at == -1:
            raise ValueError("'Proposal topics' section not found in 1on1 file.")

        lines.insert(insert_at + 1, f"- {topic}\n")
        self.file_service.write_lines_to_file(file_path, lines)
        console.print(f"[green]✓[/green] Topic added: {topic}")
