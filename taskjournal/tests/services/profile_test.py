from pathlib import Path

from pytest import fixture, raises

from taskjournal.config import read_active_profile
from taskjournal.services.profile import ProfileService


@fixture
def service(tmp_path: Path) -> ProfileService:
    (tmp_path / ".env").write_text("")
    (tmp_path / "catalunyamedieval.env").write_text("")
    (tmp_path / "alpha.env").write_text("")
    return ProfileService(
        config_dir=tmp_path, active_profile_file=tmp_path / "active_profile"
    )


class TestProfileService:

    def test_lists_default_first_then_named_profiles(
        self, service: ProfileService
    ) -> None:
        assert service.list_profiles() == ["default", "alpha", "catalunyamedieval"]

    def test_saved_profile_is_default_until_one_is_chosen(
        self, service: ProfileService
    ) -> None:
        assert service.saved_profile() == "default"

    def test_use_saves_profile_for_next_runs(self, service: ProfileService) -> None:
        assert service.use(" catalunyamedieval ") == "catalunyamedieval"

        assert service.saved_profile() == "catalunyamedieval"
        assert read_active_profile(service.active_profile_file) == "catalunyamedieval"

    def test_use_default_forgets_saved_profile(self, service: ProfileService) -> None:
        service.use("alpha")

        service.use("default")

        assert not service.active_profile_file.exists()
        assert read_active_profile(service.active_profile_file) == ""

    def test_use_rejects_missing_and_invalid_profiles(
        self, service: ProfileService
    ) -> None:
        with raises(FileNotFoundError, match="WK_PROFILE=nope wk setup"):
            service.use("nope")
        with raises(ValueError):
            service.use("../work")
        assert service.saved_profile() == "default"
