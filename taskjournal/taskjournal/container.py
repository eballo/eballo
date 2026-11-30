from dependency_injector import containers, providers

import taskjournal.config as config
from taskjournal.commands.commands import CommandManager
from taskjournal.repositories.task_formatter import (
    MarkdownFormatStrategy,
    PlainTextFormatStrategy,
    TaskFormatter,
)
from taskjournal.services.backup import BackupService
from taskjournal.services.ai.base import NullAIService
from taskjournal.services.ai.claude_code import ClaudeCodeService
from taskjournal.services.file import FileService
from taskjournal.services.calendar.fireman import FiremanService
from taskjournal.services.integrations.github import GithubService
from taskjournal.services.integrations.github_gateway import GitHubGateway
from taskjournal.services.calendar.holidays import HolidayService
from taskjournal.services.integrations.jira import JiraService
from taskjournal.services.integrations.jira_gateway import JiraGateway
from taskjournal.services.integrations.jira_mapping import JiraTaskMapper
from taskjournal.services.migration import MigrationService
from taskjournal.services.ai.openai import OpenAIService
from taskjournal.services.parser import DailyParserService
from taskjournal.services.schedule import ScheduleService
from taskjournal.services.setup import SetupService
from taskjournal.services.task_manager import TaskManager
from taskjournal.services.time import TimeService
from taskjournal.services.wifi import WifiService
from taskjournal.services.calendar.working_days import WorkingDaysService
from taskjournal.services.recurring import RecurringTasksService
from taskjournal.services.profile import ProfileService
from taskjournal.services.roadmap import RoadmapService
from taskjournal.services.daily_audit import DailyAuditService
from taskjournal.services.daily_sync import DailySyncService
from taskjournal.services.daily_statistics import DailyStatisticsService
from taskjournal.services.feedback import FeedbackService
from taskjournal.services.integrations.screentime import ScreenTimeService


class AppContainer(containers.DeclarativeContainer):
    # Stateless utilities — singletons with no dependencies
    file_service = providers.Singleton(FileService)
    time_service = providers.Singleton(TimeService)

    # Core services — all config values injected here, not in the service files
    jira_gateway = providers.Singleton(
        JiraGateway,
        api_token=config.JIRA_API_TOKEN,
        email=config.JIRA_EMAIL,
        organization=config.JIRA_ORGANIZATION,
    )
    jira_task_mapper = providers.Singleton(JiraTaskMapper)
    jira = providers.Singleton(
        JiraService,
        api_token=config.JIRA_API_TOKEN,
        email=config.JIRA_EMAIL,
        board_id=config.JIRA_BOARD_ID,
        organization=config.JIRA_ORGANIZATION,
        gateway=jira_gateway,
        mapper=jira_task_mapper,
    )
    github_gateway = providers.Singleton(GitHubGateway, token=config.GIT_HUB_TOKEN)
    github = providers.Singleton(
        GithubService,
        token=config.GIT_HUB_TOKEN,
        org_name=config.GIT_HUB_ORGANIZATION_NAME,
        gateway=github_gateway,
    )
    openai = providers.Singleton(
        OpenAIService,
        api_key=config.OPENAI_API_KEY,
    )
    claude_code = providers.Singleton(ClaudeCodeService)
    null_ai = providers.Singleton(NullAIService)

    # Selects the active AI service based on AI_PROVIDER config value
    # Accepted values: "openai", "claude_code", "none"
    ai_service = providers.Selector(
        lambda: config.AI_PROVIDER if config.AI_PROVIDER in ("openai", "claude_code") else "none",
        openai=openai,
        claude_code=claude_code,
        none=null_ai,
    )

    backup_service = providers.Singleton(
        BackupService,
        backup_dir=config.BACKUP_DIR,
        base_dir=config.BASE_DIR,
    )
    schedule_service = providers.Singleton(ScheduleService)
    wifi_service = providers.Singleton(
        WifiService,
        home_wifi=config.HOME_WIFI,
        office_wifi=config.OFFICE_WIFI,
    )

    setup_service = providers.Singleton(SetupService)
    md_format_strategy = providers.Singleton(MarkdownFormatStrategy)
    txt_format_strategy = providers.Singleton(PlainTextFormatStrategy)
    format_strategy = providers.Selector(
        lambda: "txt" if config.TEMPLATE_FORMAT == "txt" else "md",
        md=md_format_strategy,
        txt=txt_format_strategy,
    )
    task_formatter = providers.Singleton(TaskFormatter, strategy=format_strategy)
    recurring_service = providers.Singleton(RecurringTasksService)
    roadmap_service = providers.Singleton(RoadmapService, roadmap_file=config.ROADMAP_FILE)
    profile_service = providers.Singleton(
        ProfileService,
        config_dir=config.CONFIG_DIR,
        active_profile_file=config.ACTIVE_PROFILE_FILE,
    )
    daily_parser = providers.Singleton(DailyParserService)
    feedback_service = providers.Singleton(FeedbackService, base_dir=str(config.BASE_DIR))
    screen_time_service = providers.Singleton(ScreenTimeService, enabled=config.SCREEN_TIME_ENABLED)

    # Services with runtime dependencies — factories (args passed at call time)
    holiday_service = providers.Factory(HolidayService)
    fireman_service = providers.Factory(FiremanService)

    # year passed at call time; parser is injected
    working_days_service = providers.Factory(
        WorkingDaysService,
        parser=daily_parser,
        holidays_enabled=config.HOLIDAYS_ENABLED,
    )

    # Task manager — singleton with injected parser and wifi
    task_manager = providers.Singleton(
        TaskManager,
        parser=daily_parser,
        wifi_service=wifi_service,
    )

    daily_audit = providers.Singleton(
        DailyAuditService,
        file_service=file_service,
        time_service=time_service,
        parser=daily_parser,
    )
    daily_sync = providers.Singleton(
        DailySyncService,
        jira=jira,
        github=github,
        task_formatter=task_formatter,
        file_service=file_service,
        parser=daily_parser,
    )
    daily_statistics = providers.Singleton(
        DailyStatisticsService,
        parser=daily_parser,
        audit=daily_audit,
        holidays_enabled=config.HOLIDAYS_ENABLED,
    )

    # Composite services
    migration = providers.Singleton(
        MigrationService,
        task_formatter=task_formatter,
        parser=daily_parser,
        task_manager=task_manager,
    )

    command_manager = providers.Factory(
        CommandManager,
        jira=jira,
        github=github,
        task_formatter=task_formatter,
        ai_service=ai_service,
        parser=daily_parser,
        task_manager=task_manager,
        backup_service=backup_service,
        schedule_service=schedule_service,
        file_service=file_service,
        time_service=time_service,
        recurring_service=recurring_service,
        roadmap_service=roadmap_service,
        profile_service=profile_service,
        feedback_service=feedback_service,
        screen_time_service=screen_time_service,
        daily_alarms_enabled=config.DAILY_ALARMS_ENABLED,
        daily_audit=daily_audit,
        daily_sync=daily_sync,
        daily_statistics=daily_statistics,
        work_hours_enabled=config.WORK_HOURS_ENABLED,
        holidays_enabled=config.HOLIDAYS_ENABLED,
        fireman_enabled=config.FIREMAN_ENABLED,
    )
