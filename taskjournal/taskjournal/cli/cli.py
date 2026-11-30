from datetime import datetime

from typer import Exit, Typer, Context, Option

from taskjournal.cli import version as app_version
from taskjournal.config import PROFILE
from taskjournal.container import AppContainer
from taskjournal.cli.commands.alarm import build_app as build_alarm
from taskjournal.cli.commands.backup import build_app as build_backup
from taskjournal.cli.commands.daily import build_app as build_daily
from taskjournal.cli.commands.doctor import build_app as build_doctor
from taskjournal.cli.commands.fireman import build_app as build_fireman
from taskjournal.cli.commands.holidays import build_app as build_holidays
from taskjournal.cli.commands.info import build_app as build_info
from taskjournal.cli.commands.migrate import build_app as build_migrate
from taskjournal.cli.commands.pr import build_app as build_pr
from taskjournal.cli.commands.profile import build_app as build_profile
from taskjournal.cli.commands.report import build_app as build_report
from taskjournal.cli.commands.roadmap import build_app as build_roadmap
from taskjournal.cli.commands.search import build_app as build_search
from taskjournal.cli.commands.services import build_app as build_services
from taskjournal.cli.commands.setup import build_app as build_setup
from taskjournal.cli.commands.statistics import build_app as build_statistics
from taskjournal.cli.commands.feedback import build_app as build_feedback
from taskjournal.cli.commands.fun import build_app as build_fun
from taskjournal.cli.commands.note import build_app as build_note
from taskjournal.cli.commands.standup import build_app as build_standup
from taskjournal.cli.commands.task import build_app as build_task
from taskjournal.cli.commands.week import build_app as build_week
from taskjournal.cli.help_order import GroupedHelpOrder
from taskjournal.services.logger import logger, configure_logging

APP_NAME = "wk"


def _version_callback(value: bool) -> None:
    if value:
        configure_logging()
        profile_suffix = f" (profile: {PROFILE})" if PROFILE else ""
        logger.info(f"{APP_NAME} {app_version}{profile_suffix}")
        raise Exit()


def create_app(container: AppContainer | None = None) -> Typer:
    app = Typer(
        cls=GroupedHelpOrder,
        name=APP_NAME,
        rich_markup_mode="rich",
        pretty_exceptions_enable=False,
        help=(
            "A CLI tool to organize your work by managing notes, summaries, reports.\n\n"
            "Helping you stay on track and communicate progress effectively.\n\n"
            "Use --help on any command to see detailed options and examples."
        ),
        no_args_is_help=True,
    )

    app.add_typer(build_daily(), name="daily", rich_help_panel="📋 Daily workflow")
    app.add_typer(build_alarm(), name="alarm", rich_help_panel="📋 Daily workflow")
    app.add_typer(build_task(), name="task", rich_help_panel="📋 Daily workflow")
    app.add_typer(build_roadmap(), name="roadmap", rich_help_panel="📋 Daily workflow")
    app.add_typer(build_note(), name="note", rich_help_panel="📋 Daily workflow")
    app.add_typer(build_standup(), name="standup", rich_help_panel="📋 Daily workflow")
    app.add_typer(build_feedback(), name="feedback", rich_help_panel="📋 Daily workflow")
    # Reports
    app.add_typer(build_week(), name="week", rich_help_panel="📊 Reports")
    app.add_typer(build_report(), name="report", rich_help_panel="📊 Reports")
    app.add_typer(build_statistics(), name="statistics", rich_help_panel="📊 Reports")
    # Calendar
    app.add_typer(build_holidays(), name="holidays", rich_help_panel="📅 Calendar")
    app.add_typer(build_fireman(), name="fireman", rich_help_panel="📅 Calendar")
    # Admin
    app.add_typer(build_setup(), name="setup", rich_help_panel="🔧 Admin")
    app.add_typer(build_profile(), name="profile", rich_help_panel="🔧 Admin")
    app.add_typer(build_doctor(), name="doctor", rich_help_panel="🔧 Admin")
    app.add_typer(build_backup(), name="backup", rich_help_panel="🔧 Admin")
    app.add_typer(build_migrate(), name="migrate", rich_help_panel="🔧 Admin")
    # Tools
    app.add_typer(build_pr(), name="pr", rich_help_panel="🗂️ Tools")
    app.add_typer(build_services(), name="services", rich_help_panel="🗂️ Tools")
    app.add_typer(build_search(), name="search", rich_help_panel="🗂️ Tools")
    app.add_typer(build_info(), name="info", rich_help_panel="🗂️ Tools")
    app.add_typer(build_fun(), name="joke", rich_help_panel="🗂️ Tools")

    if container is None:
        container = AppContainer()

    # Root callback (global flags)
    @app.callback()
    def _root(
        ctx: Context,
        _version: bool = Option(
            False,
            "--version",
            help="Show the application version and exit.",
            callback=_version_callback,
            is_eager=True,
        ),
        debug: bool = Option(
            False,
            "--debug",
            help="Enable debug logging (verbose output).",
            show_default=True,
        ),
    ) -> None:
        configure_logging(debug)

        obj = ctx.ensure_object(dict)
        obj.update(
            {
                "version": app_version,
                "debug": debug,
                "container": container,
                "manager": container.command_manager(debug=debug),
                "today": datetime.now(),
            }
        )

    return app
