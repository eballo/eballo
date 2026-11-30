from sys import exit as sys_exit

from rich.table import Table
from typer import Argument, Context, Option, Typer

from taskjournal.cli.context import get_manager, get_today, parse_date
from taskjournal.models.roadmap import RoadmapItem
from taskjournal.services.logger import console, logger
from taskjournal.services.roadmap import short_title


def _print_items(items: list[RoadmapItem]) -> None:
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("id", style="bold cyan", no_wrap=True)
    table.add_column("priority", no_wrap=True)
    table.add_column("task")
    table.add_column("status", style="dim")

    epic = None
    for item in items:
        if item.epic != epic:
            if epic is not None:
                table.add_row("", "", "", "")
            epic = item.epic
            table.add_row("", "", f"[bold]{epic}[/bold]", "")
        status = (
            "" if item.status in ("", "⏳") else short_title(item.status, max_length=40)
        )
        title = (
            f"[dim]{short_title(item.title)}[/dim]"
            if item.done
            else short_title(item.title)
        )
        table.add_row(item.id, item.priority[:1], title, status)
    console.print(table)


def build_app() -> Typer:
    app = Typer(
        help="Browse the roadmap and pick tasks into today's notes.",
        pretty_exceptions_enable=False,
    )

    @app.callback(invoke_without_command=True)
    def roadmap_list(
        ctx: Context,
        include_done: bool = Option(
            False, "--all", help="Include done and discarded tasks."
        ),
        epic: str | None = Option(
            None, "--epic", "-e", help="Epic number or part of its name."
        ),
        search: str | None = Option(
            None, "--search", "-s", help="Text to look for in the task."
        ),
    ) -> None:
        """List pending roadmap tasks, grouped by epic.

        Examples:
          wk roadmap
          wk roadmap --epic 18
          wk roadmap --search omap
          wk roadmap pick 18.2
        """
        if ctx.invoked_subcommand is not None:
            return
        try:
            items = get_manager(ctx).list_roadmap(
                include_done=include_done, epic=epic, search=search
            )
        except (FileNotFoundError, ValueError) as e:
            logger.error(f"{e} Set ROADMAP_FILE in your .env.")
            sys_exit(1)
        if not items:
            console.print("No roadmap tasks found.")
            return
        _print_items(items)
        console.print(
            f"\n[dim]{len(items)} task(s) · wk roadmap pick <id> adds one to today's notes[/dim]"
        )

    @app.command("pick", help="Add a roadmap task to today's planned tasks.")
    def roadmap_pick(
        ctx: Context,
        item_id: str = Argument(..., help="Roadmap task id, e.g. 18.2."),
        date: str | None = Option(None, "--date", help="Date: 'YYYY-MM-DD'."),
    ) -> None:
        today = parse_date(date) if date else get_today(ctx)
        try:
            description = get_manager(ctx).pick_roadmap_item(item_id, today)
        except FileNotFoundError as e:
            logger.error(f"{e}. Run 'wk daily start' first.")
            sys_exit(1)
        except (KeyError, ValueError) as e:
            logger.error(e.args[0] if e.args else str(e))
            sys_exit(1)
        console.print(f"[green]✓[/green] Added: {description}")

    return app
