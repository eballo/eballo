from pathlib import Path
from re import fullmatch

from taskjournal.services.base import BaseService

DEFAULT_PROFILE = "default"


class ProfileService(BaseService):
    """Lists the profiles in the config folder and stores which one `wk` uses."""

    def __init__(self, config_dir: Path, active_profile_file: Path) -> None:
        self.config_dir = config_dir
        self.active_profile_file = active_profile_file

    @property
    def name(self) -> str:
        return "Profiles"

    def list_profiles(self) -> list[str]:
        named = sorted(
            p.stem for p in self.config_dir.glob("*.env") if p.name != ".env"
        )
        return [DEFAULT_PROFILE, *named]

    def saved_profile(self) -> str:
        try:
            saved = self.active_profile_file.read_text(encoding="utf-8").strip()
        except OSError:
            return DEFAULT_PROFILE
        return saved or DEFAULT_PROFILE

    def use(self, profile: str) -> str:
        profile = profile.strip()
        if profile == DEFAULT_PROFILE:
            self.active_profile_file.unlink(missing_ok=True)
            return DEFAULT_PROFILE
        if not fullmatch(r"[A-Za-z0-9_-]+", profile):
            raise ValueError(
                f"Invalid profile '{profile}': use only letters, digits, '-' and '_'."
            )
        if profile not in self.list_profiles():
            raise FileNotFoundError(
                f"No profile '{profile}': create {self.config_dir / f'{profile}.env'} "
                f"first (WK_PROFILE={profile} wk setup)."
            )
        self.active_profile_file.parent.mkdir(parents=True, exist_ok=True)
        self.active_profile_file.write_text(f"{profile}\n", encoding="utf-8")
        return profile
