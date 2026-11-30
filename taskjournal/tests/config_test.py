from pathlib import Path

from pytest import raises

from taskjournal.config import default_dir_for, env_path_for, resolve_profile


class TestResolveProfile:
    def test_empty_means_default_profile(self) -> None:
        assert resolve_profile(None) == ""
        assert resolve_profile("  ") == ""

    def test_valid_name_is_trimmed(self) -> None:
        assert resolve_profile(" catalunyamedieval ") == "catalunyamedieval"

    def test_rejects_path_like_names(self) -> None:
        with raises(SystemExit):
            resolve_profile("../work")


class TestEnvPathFor:
    def test_default_profile_uses_dot_env(self, tmp_path: Path) -> None:
        assert env_path_for("", tmp_path) == tmp_path / ".env"

    def test_named_profile_uses_own_file(self, tmp_path: Path) -> None:
        assert env_path_for("cm", tmp_path) == tmp_path / "cm.env"


class TestDefaultDirFor:
    def test_default_profile_keeps_legacy_folder(self) -> None:
        assert (
            default_dir_for("DailyNotes", "")
            == Path.home() / "Documents" / "DailyNotes"
        )

    def test_named_profile_gets_separate_folder(self) -> None:
        assert (
            default_dir_for("DailyNotes", "cm")
            == Path.home() / "Documents" / "DailyNotes-cm"
        )
