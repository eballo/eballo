import logging
import os
from pathlib import Path
from re import fullmatch

from dotenv import load_dotenv

from taskjournal.constants import PLACEHOLDER_HOME_WIFI, PLACEHOLDER_OFFICE_WIFI

CONFIG_DIR = Path.home() / ".config" / "taskjournal"
# Written by `wk profile use`; WK_PROFILE still wins so one command can override it.
ACTIVE_PROFILE_FILE = CONFIG_DIR / "active_profile"


def resolve_profile(raw: str | None) -> str:
    profile = (raw or "").strip()
    if profile and not fullmatch(r"[A-Za-z0-9_-]+", profile):
        raise SystemExit(
            f"Invalid WK_PROFILE '{profile}': use only letters, digits, '-' and '_'."
        )
    return profile


def read_active_profile(path: Path = ACTIVE_PROFILE_FILE) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def env_path_for(profile: str, config_dir: Path = CONFIG_DIR) -> Path:
    return config_dir / (f"{profile}.env" if profile else ".env")


def default_dir_for(name: str, profile: str) -> Path:
    # Named profiles get their own default folders so a missing profile .env
    # never writes into the default journal.
    return Path.home() / "Documents" / (f"{name}-{profile}" if profile else name)


PROFILE = resolve_profile(os.getenv("WK_PROFILE") or read_active_profile())
ENV_PATH = env_path_for(PROFILE)
DEFAULT_BASE_DIR = default_dir_for("DailyNotes", PROFILE)
DEFAULT_BACKUP_DIR = default_dir_for("Backup", PROFILE)

if not ENV_PATH.exists():
    logging.warning(f"⚠️  Warning: {ENV_PATH} not found. Using default values.")

load_dotenv(ENV_PATH)

# Constants loaded from .env
BASE_DIR = os.getenv("BASE_DIR", DEFAULT_BASE_DIR)
_bp_env = os.getenv("BASE_PROJECT", "")
BASE_PROJECT = Path(_bp_env) if _bp_env else Path(__file__).parent
BACKUP_DIR = os.getenv("BACKUP_DIR", DEFAULT_BACKUP_DIR)
# Template paths
TEMPLATE_FORMAT = os.getenv("TEMPLATE_FORMAT", "md")
TEMPLATES_DIR = f"templates/{TEMPLATE_FORMAT}"
HOLIDAYS_FILE = f"holidays/holidays.{TEMPLATE_FORMAT}"
FIREMAN_WEEKS_FILE = f"fireman/fireman_weeks.{TEMPLATE_FORMAT}"
DAILY_NOTES_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/dailyNotes.{TEMPLATE_FORMAT}"
)
WEEK_SUMMARY_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/weekSummary.{TEMPLATE_FORMAT}"
)
MONTH_REVIEW_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/month.{TEMPLATE_FORMAT}"
)
HALF_YEAR_REVIEW_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/halfYear.{TEMPLATE_FORMAT}"
)
RETRO_TEMPLATE = os.path.join(BASE_PROJECT, f"{TEMPLATES_DIR}/retro.{TEMPLATE_FORMAT}")
ONE_ON_ONE_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/1on1.{TEMPLATE_FORMAT}"
)
QUARTER_REVIEW_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/quarter.{TEMPLATE_FORMAT}"
)
YEAR_REVIEW_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/year.{TEMPLATE_FORMAT}"
)
FEEDBACK_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/feedback.{TEMPLATE_FORMAT}"
)
HOLIDAYS_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/holidays.{TEMPLATE_FORMAT}"
)
FIREMAN_WEEKS_TEMPLATE = os.path.join(
    BASE_PROJECT, f"{TEMPLATES_DIR}/fireman_weeks.{TEMPLATE_FORMAT}"
)

# Screen Time
SCREEN_TIME_ENABLED = os.getenv("SCREEN_TIME_ENABLED", "false").lower() == "true"

# Daily alarms
DAILY_ALARMS_ENABLED = os.getenv("DAILY_ALARMS_ENABLED", "true").lower() == "true"

# Optional workday features — side projects usually have no fixed hours,
# public holidays or on-call (fireman) rota.
WORK_HOURS_ENABLED = os.getenv("WORK_HOURS_ENABLED", "true").lower() == "true"
HOLIDAYS_ENABLED = os.getenv("HOLIDAYS_ENABLED", "true").lower() == "true"
FIREMAN_ENABLED = os.getenv("FIREMAN_ENABLED", "true").lower() == "true"

# Jira
JIRA_ORGANIZATION = os.getenv("JIRA_ORGANIZATION", "organization")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "your-jira-key")
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "<EMAIL>")
JIRA_BOARD_ID = os.getenv("JIRA_BOARD_ID", "your-jira-board-id")

# github
GIT_HUB_ORGANIZATION_NAME = os.getenv(
    "GIT_HUB_ORGANIZATION_NAME", "your-github-organization"
)
GIT_HUB_TOKEN = os.getenv("GIT_HUB_TOKEN", "your-github-token")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "your-openai-api-key")
AI_PROVIDER = os.getenv("AI_PROVIDER", "claude_code")

MANAGER_NAME = os.getenv("MANAGER_NAME", "")

# Wifi
HOME_WIFI = os.getenv("HOME_WIFI", PLACEHOLDER_HOME_WIFI)
OFFICE_WIFI = os.getenv("OFFICE_WIFI", PLACEHOLDER_OFFICE_WIFI)

# Editor
EDITOR_APP = os.getenv("EDITOR_APP", "Obsidian")

# Roadmap markdown file to pick tasks from (wk roadmap)
ROADMAP_FILE = os.getenv("ROADMAP_FILE", "")
