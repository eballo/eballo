from sys import exit as sys_exit

from typer import Argument, Context, Typer

from taskjournal.cli.context import get_manager
from taskjournal.config import PROFILE
from taskjournal.services.logger import console, logger
from taskjournal.services.profile import DEFAULT_PROFILE


def build_app() -> Typer:
    app = Typer(
        help="Show and switch the journal profile (e.g. work or a side project).",
        pretty_exceptions_enable=False,
    )

    @app.callback(invoke_without_command=True)
    def profile_list(ctx: Context) -> None:
        """List profiles and mark the one in use.

        Examples:
          wk profile
          wk profile use catalunyamedieval
          wk profile use default
        """
        if ctx.invoked_subcommand is not None:
            return
        manager = get_manager(ctx)
        current = PROFILE or DEFAULT_PROFILE
        for profile in manager.list_profiles():
            marker = "[green]●[/green]" if profile == current else " "
            console.print(f"{marker} {profile}")
        if current != manager.saved_profile():
            console.print(
                f"\n[dim]WK_PROFILE={current} overrides the saved profile in this shell.[/dim]"
            )

    @app.command("use", help="Use a profile from now on, in every terminal.")
    def profile_use(
        ctx: Context,
        profile: str = Argument(
            ..., help="Profile name, or 'default' for ~/.config/taskjournal/.env."
        ),
    ) -> None:
        try:
            chosen = get_manager(ctx).use_profile(profile)
        except (FileNotFoundError, ValueError) as e:
            logger.error(str(e))
            sys_exit(1)
        console.print(f"[green]✓[/green] Using profile: {chosen}")

    return app
