from datetime import datetime
from os.path import join
from unittest.mock import AsyncMock

from pytest import fixture, mark
from pytest_mock import MockerFixture

from taskjournal.commands.commands import CommandManager
from taskjournal.services.calendar.fireman import FiremanService
from taskjournal.services.calendar.holidays import HolidayService
from taskjournal.services.calendar.working_days import WorkingDaysService
from taskjournal.services.daily_statistics import DailyStatisticsService


@fixture
def no_hours_cmd(mocker: MockerFixture) -> CommandManager:
    time_service = mocker.MagicMock(name="TimeServiceMock")
    return CommandManager(
        jira=mocker.MagicMock(name="JiraServiceMock"),
        github=mocker.MagicMock(name="GithubServiceMock"),
        task_formatter=mocker.MagicMock(name="TaskFormatterMock"),
        ai_service=mocker.MagicMock(name="AIServiceMock"),
        parser=mocker.MagicMock(name="DailyParserServiceMock"),
        task_manager=mocker.MagicMock(name="TaskManagerMock"),
        backup_service=mocker.MagicMock(name="BackupServiceMock"),
        schedule_service=mocker.MagicMock(name="ScheduleServiceMock"),
        file_service=mocker.MagicMock(name="FileServiceMock"),
        time_service=time_service,
        roadmap_service=mocker.MagicMock(name="RoadmapServiceMock"),
        profile_service=mocker.MagicMock(name="ProfileServiceMock"),
        daily_alarms_enabled=True,
        work_hours_enabled=False,
        holidays_enabled=False,
        fireman_enabled=False,
    )


class TestWorkHoursDisabled:

    @mark.asyncio
    async def test_create_daily_notes__skips_balance_finish_and_alarms(
        self,
        no_hours_cmd: CommandManager,
        mocker: MockerFixture,
        fixed_datetime: datetime,
        temp_week_folder: str,
    ) -> None:
        # given
        cmd = no_hours_cmd
        path = join(temp_week_folder, "2025-01-15-DailyNotes.md")
        mocker.patch.object(cmd._daily, "_get_daily_notes_file_path", return_value=path)
        mocker.patch("taskjournal.commands.daily.exists", return_value=False)
        cmd.file_service.load_template.return_value = "Break: {{break_time}}"
        cmd.task_manager.get_default_tasks.return_value = []
        cmd.task_manager.get_previous_pending_tasks.return_value = []
        cmd.jira.get_active_sprint.return_value = None
        cmd.jira.get_current_sprint_tasks_not_done_assigned_to_me = AsyncMock(
            return_value=[]
        )
        cmd.jira.get_current_sprint_tasks_in_code_review = AsyncMock(return_value=[])
        cmd.github.update_status_if_task_reviewed = AsyncMock(return_value=[])
        mocker.patch.object(
            cmd._daily, "get_streak_stats", return_value={"current": 1, "longest": 1}
        )
        alarm = mocker.patch.object(cmd._daily, "_schedule_macos_alarm")
        cp = mocker.patch("taskjournal.commands.daily.console.print")

        # when
        await cmd.create_daily_notes(fixed_datetime, force=False)

        # then
        written = cmd.file_service.write_to_file.call_args.args[1]
        assert written == "Break: 00:00"
        printed = " ".join(" ".join(map(str, c.args)) for c in cp.mock_calls)
        assert "estimated finish" not in printed
        assert "expected" not in printed
        assert "Streak" in printed
        alarm.assert_not_called()
        cmd.time_service.estimated_finish_time.assert_not_called()

    @mark.asyncio
    async def test_fix_note_automatically__does_not_invent_end_time(
        self,
        no_hours_cmd: CommandManager,
        mocker: MockerFixture,
    ) -> None:
        # given
        fix_end = mocker.patch.object(
            no_hours_cmd._daily, "fix_end_time_and_time_spent"
        )

        # when
        fixed = await no_hours_cmd._daily.fix_note_automatically(
            "2025-01-15", "note.md", ["missing end time"]
        )

        # then
        assert fixed == []
        fix_end.assert_not_called()


class TestCalendarDisabled:

    def test_fireman_service__disabled_skips_file_and_is_never_fireman_week(
        self, mocker: MockerFixture, fixed_datetime: datetime
    ) -> None:
        # given
        load = mocker.patch.object(FiremanService, "load_and_parse")

        # when
        service = FiremanService(fixed_datetime, enabled=False)

        # then
        load.assert_not_called()
        assert service.is_fireman_week() is False

    def test_holiday_service__disabled_ignores_existing_file(
        self, temp_holiday_file: str
    ) -> None:
        # when
        service = HolidayService(filepath=temp_holiday_file, enabled=False)

        # then
        assert service.holidays == {}

    def test_working_days__disabled_holidays_uses_empty_calendar(
        self, mocker: MockerFixture
    ) -> None:
        # given
        load = mocker.patch.object(HolidayService, "load_and_parse")

        # when
        service = WorkingDaysService(year=2025, holidays_enabled=False)

        # then
        load.assert_not_called()
        assert service.holiday_service.holidays == {}

    def test_command_manager__passes_flags_to_reports(
        self, no_hours_cmd: CommandManager
    ) -> None:
        assert no_hours_cmd._reports.holidays_enabled is False
        assert no_hours_cmd._reports.fireman_enabled is False
        assert no_hours_cmd._reports._working_days(2025).holiday_service.holidays == {}

    def test_statistics__disabled_holidays_skip_holiday_file(
        self, mocker: MockerFixture, fixed_datetime: datetime
    ) -> None:
        # given
        load = mocker.patch.object(HolidayService, "load_and_parse")
        audit = mocker.MagicMock()
        audit.iter_streak_dates.return_value = iter([fixed_datetime.date()])
        service = DailyStatisticsService(
            mocker.MagicMock(), audit, holidays_enabled=False
        )

        # when
        stats = service.get_streak_stats(fixed_datetime)

        # then
        load.assert_not_called()
        assert stats["current"] == 1
