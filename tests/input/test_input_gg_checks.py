"""Test suite for parse_config function."""

import tempfile
from pathlib import Path
from typing import Any, Dict, List

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gatorgrade.input import in_file_path
from gatorgrade.input.checks import GatorGraderCheck, ShellCheck
from gatorgrade.input.in_file_path import (
    reformat_yaml_data,
    remove_empty_documents,
)
from gatorgrade.input.parse_config import (
    _platform_config_dir,
    get_auto_hint_model,
    get_config_dir,
    get_due_date,
    get_due_date_aliases_present,
    get_front_matter,
    get_project_name,
    get_system_prompt_file,
    get_validation_phrases_file,
    has_due_date_field,
    parse_config,
    resolve_config_path,
)


def test_parse_config_returns_error_for_invalid_yaml(tmp_path: Path) -> None:
    """Test parse_config returns an error message for invalid YAML content."""
    # given an invalid YAML file
    invalid_yaml = tmp_path / "invalid.yml"
    invalid_yaml.write_text("*invalid: yaml: [content")
    # when parse_config is run
    checks, error = parse_config(invalid_yaml)
    # then checks is empty and error contains details
    assert checks == []
    assert error is not None


def test_parse_config_returns_error_for_directory() -> None:
    """Test parse_config returns an error when given a directory instead of a file."""
    # given a directory path (e.g., --config .gatorgrade instead of --config gatorgrade.yml)
    with tempfile.TemporaryDirectory() as tmp_dir:
        dir_path = Path(tmp_dir) / "test_dir"
        dir_path.mkdir()
        # when parse_config is run with a directory
        checks, error = parse_config(dir_path)
        # then checks is empty and error mentions it is a directory
        assert checks == []
        assert error is not None
        assert "directory" in error.lower()
        assert "not a file" in error.lower()


def test_get_due_date_returns_datetime_when_specified(tmp_path: Path) -> None:
    """Test get_due_date returns a datetime from the front matter."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'due_date: "2026-12-15T23:59:00"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is not None
    assert result.year == 2026  # noqa: PLR2004
    assert result.month == 12  # noqa: PLR2004
    assert result.day == 15  # noqa: PLR2004
    assert result.hour == 23  # noqa: PLR2004
    assert result.minute == 59  # noqa: PLR2004


def test_get_due_date_accepts_date_only(tmp_path: Path) -> None:
    """Test get_due_date accepts date-only format (no time)."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'due_date: "2026-12-15"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is not None
    assert result.year == 2026  # noqa: PLR2004
    assert result.month == 12  # noqa: PLR2004
    assert result.day == 15  # noqa: PLR2004
    assert result.hour == 0
    assert result.minute == 0


def test_get_due_date_returns_none_when_missing(tmp_path: Path) -> None:
    """Test get_due_date returns None when no due_date field."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is None


def test_get_due_date_handles_invalid_format(tmp_path: Path) -> None:
    """Test get_due_date returns None for unparseable date strings."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'due_date: "not-a-date"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is None


def test_has_due_date_field_returns_true_when_present(tmp_path: Path) -> None:
    """Test has_due_date_field returns True when due_date is in the config."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'due_date: "2026-12-15"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = has_due_date_field(config_file)
    assert result is True


def test_get_system_prompt_file_returns_none_on_yaml_error(
    tmp_path: Path,
) -> None:
    """get_system_prompt_file returns None on YAML parse error."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'name: "unclosed string\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_system_prompt_file(config_file)
    assert result is None


def test_get_validation_phrases_file_returns_none_on_yaml_error(
    tmp_path: Path,
) -> None:
    """get_validation_phrases_file returns None on YAML parse error."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'name: "unclosed string\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_validation_phrases_file(config_file)
    assert result is None


def test_get_system_prompt_file_returns_filename_when_specified(
    tmp_path: Path,
) -> None:
    """get_system_prompt_file returns the filename from the front matter."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'system_prompt_file: "my_prompt.md"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_system_prompt_file(config_file)
    assert result == "my_prompt.md"


def test_get_system_prompt_file_returns_empty_string(
    tmp_path: Path,
) -> None:
    """get_system_prompt_file returns empty string when set to empty."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'system_prompt_file: ""\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_system_prompt_file(config_file)
    assert result == ""


def test_get_system_prompt_file_returns_none_when_missing(
    tmp_path: Path,
) -> None:
    """get_system_prompt_file returns None when no system_prompt_file field."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_system_prompt_file(config_file)
    assert result is None


def test_get_validation_phrases_file_returns_filename_when_specified(
    tmp_path: Path,
) -> None:
    """get_validation_phrases_file returns the filename from the front matter."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'validation_phrases_file: "quality.json"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_validation_phrases_file(config_file)
    assert result == "quality.json"


def test_get_validation_phrases_file_returns_empty_string(
    tmp_path: Path,
) -> None:
    """get_validation_phrases_file returns empty string when set to empty."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'validation_phrases_file: ""\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_validation_phrases_file(config_file)
    assert result == ""


def test_get_validation_phrases_file_returns_none_when_missing(
    tmp_path: Path,
) -> None:
    """get_validation_phrases_file returns None when not specified."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        '  command: "echo hello"\n'
    )
    result = get_validation_phrases_file(config_file)
    assert result is None


class TestGetConfigDir:
    """Tests for the get_config_dir function."""

    def test_returns_path(self) -> None:
        """get_config_dir always returns a Path."""
        result = get_config_dir()
        assert isinstance(result, Path)

    def test_env_var_overrides(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """$GATORGRADE_CONFIG_DIR overrides the default config dir."""
        monkeypatch.setenv("GATORGRADE_CONFIG_DIR", "/tmp/my-config")
        result = get_config_dir()
        assert result == Path("/tmp/my-config")


class TestPlatformConfigDir:
    """Tests for the _platform_config_dir function."""

    def test_returns_path(self) -> None:
        """_platform_config_dir always returns a Path."""
        result = _platform_config_dir()
        assert isinstance(result, Path)
        assert "gatorgrade" in str(result).lower()


class TestResolveConfigPath:
    """Tests for the resolve_config_path function."""

    def test_absolute_path_returned_as_is(self) -> None:
        """Absolute paths are returned unchanged."""
        result = resolve_config_path(Path("/etc/gatorgrade.yml"))
        assert result == Path("/etc/gatorgrade.yml")

    def test_file_in_cwd_is_found(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When the file exists in the CWD, it is returned."""
        config_file = tmp_path / "gatorgrade.yml"
        config_file.write_text("name: test\n")
        monkeypatch.chdir(tmp_path)
        name = Path("gatorgrade.yml")
        result = resolve_config_path(name)
        assert result == name
        assert result.resolve() == config_file.resolve()

    def test_file_in_config_dir_is_found(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When the file exists in the config dir, it is returned."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        config_file = config_dir / "gatorgrade.yml"
        config_file.write_text("name: test\n")
        monkeypatch.chdir(tmp_path)
        result = resolve_config_path(Path("gatorgrade.yml"), config_dir)
        assert result == config_file

    def test_cwd_takes_precedence_over_config_dir(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A file in the CWD takes precedence over the config dir."""
        cwd_file = tmp_path / "gatorgrade.yml"
        cwd_file.write_text("name: cwd\n")
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        config_file = config_dir / "gatorgrade.yml"
        config_file.write_text("name: config\n")
        monkeypatch.chdir(tmp_path)
        name = Path("gatorgrade.yml")
        result = resolve_config_path(name, config_dir)
        assert result == name
        assert result.resolve() == cwd_file.resolve()

    def test_file_not_found_returns_original(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When the file is not found anywhere, the original name is returned."""
        monkeypatch.chdir(tmp_path)
        result = resolve_config_path(Path("nonexistent.yml"))
        assert result == Path("nonexistent.yml")

    def test_file_not_found_in_cwd_or_config_dir_returns_original(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Returns original when not in CWD or config dir."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        monkeypatch.chdir(tmp_path)
        result = resolve_config_path(Path("nonexistent.yml"), config_dir)
        assert result == Path("nonexistent.yml")


def test_get_auto_hint_model_returns_model_id(tmp_path: Path) -> None:
    """Return the auto_hint_model value from the config front matter."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'auto_hint_model: "custom/model"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = get_auto_hint_model(config_file)
    assert result == "custom/model"


def test_get_auto_hint_model_returns_none_when_missing(tmp_path: Path) -> None:
    """Return None when the config front matter has no auto_hint_model."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = get_auto_hint_model(config_file)
    assert result is None


def test_get_auto_hint_model_handles_os_error(tmp_path: Path) -> None:
    """Return None when opening the config file raises an OSError."""
    # a directory cannot be read as a file, triggering OSError
    result = get_auto_hint_model(tmp_path)
    assert result is None


def test_get_due_date_handles_os_error(tmp_path: Path) -> None:
    """Test get_due_date returns an error when the path is a directory."""
    result, error = get_due_date(tmp_path)
    # tmp_path is a directory, so opening it as a file raises an error
    assert result is None
    assert error is not None
    assert "Could not read" in error or "Could not parse" in error


def test_get_due_date_handles_yaml_error(tmp_path: Path) -> None:
    """Test get_due_date returns an error for invalid YAML content."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text("*invalid: yaml: [content")
    result, error = get_due_date(config_file)
    assert result is None
    assert error is not None
    assert "Could not parse" in error


def test_get_due_date_accepts_timezone_aware(tmp_path: Path) -> None:
    """Test get_due_date handles timezone-aware ISO 8601 strings."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'due_date: "2026-12-15T23:59:00-05:00"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is not None
    # should be converted to naive local time (no tzinfo)
    assert result.tzinfo is None


def test_get_project_name_returns_none_on_unreadable(tmp_path: Path) -> None:
    """Test get_project_name returns None when the file cannot be read."""
    missing_file = tmp_path / "nonexistent.yml"
    result = get_project_name(missing_file)
    assert result is None


def test_get_project_name_with_yaml_error(tmp_path: Path) -> None:
    """Test get_project_name returns None for invalid YAML content."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text("*invalid: yaml: [content")
    result = get_project_name(config_file)
    assert result is None


def test_get_due_date_with_unquoted_yaml_date(tmp_path: Path) -> None:
    """Test get_due_date accepts an unquoted YAML date value."""
    config_file = tmp_path / "gatorgrade.yml"
    # an unquoted YAML date is parsed as a datetime.date object
    config_file.write_text(
        "due_date: 2026-12-15\n"
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is not None
    assert result.year == 2026  # noqa: PLR2004
    assert result.month == 12  # noqa: PLR2004
    assert result.day == 15  # noqa: PLR2004


def test_get_due_date_with_non_string_value(tmp_path: Path) -> None:
    """Test get_due_date returns error for non-string, non-date values."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "due_date: 12345\n"
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, error = get_due_date(config_file)
    assert result is None
    assert error is not None
    assert "Unsupported due date type" in error


def test_get_due_date_with_unquoted_yaml_datetime(tmp_path: Path) -> None:
    """Test get_due_date accepts an unquoted YAML datetime value."""
    config_file = tmp_path / "gatorgrade.yml"
    # unquoted ISO datetime is parsed by PyYAML as datetime.datetime
    config_file.write_text(
        "due_date: 2026-12-15T23:59:00\n"
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is not None
    assert result.year == 2026  # noqa: PLR2004
    assert result.month == 12  # noqa: PLR2004
    assert result.day == 15  # noqa: PLR2004
    assert result.hour == 23  # noqa: PLR2004
    assert result.minute == 59  # noqa: PLR2004


@pytest.mark.parametrize(
    ("fields", "count", "first"),
    [
        (["due_date"], 1, "due_date"),
        (["due_date", "due"], 2, "due_date"),
        (["date", "due"], 2, "due"),
        (["duedate", "date", "due"], 3, "duedate"),
        (["name"], 0, None),
    ],
)
def test_get_due_date_aliases_present(
    tmp_path: Path, fields: list[str], count: int, first: str | None
) -> None:
    """Test get_due_date_aliases_present detects multiple aliases correctly."""
    config_file = tmp_path / "gatorgrade.yml"
    front_matter = "\n".join(f'{f}: "2026-12-15"' for f in fields)
    config_file.write_text(
        f"{front_matter}\n"
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = get_due_date_aliases_present(config_file)
    assert len(result) == count
    if first is not None:
        assert result[0] == first


def test_has_due_date_field_returns_false_when_missing(tmp_path: Path) -> None:
    """Test has_due_date_field returns False when due_date is not in the config."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = has_due_date_field(config_file)
    assert result is False


def test_get_due_date_still_returns_none_on_invalid(tmp_path: Path) -> None:
    """Test get_due_date returns None for unparseable dates (no warning)."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'due_date: "not-a-date"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is None


def test_parse_config_gg_check_in_file_context_contains_file() -> None:
    """Test to make sure that the file context is included in the GatorGrader arguments."""
    # given a configuration file with a GatorGrader check within a file context
    config = Path(
        "tests/input/yml_test_files/gatorgrade_one_gg_check_in_file.yml"
    )
    # when parse_config is run
    output, _ = parse_config(config)
    # then the file path should be in the GatorGrader arguments
    assert isinstance(output[0], GatorGraderCheck)
    assert "file.py" in output[0].gg_args


def test_parse_config_check_gg_matchfilefragment() -> None:
    """Test to make sure the description, check name, and options appear in the GatorGrader arguments."""
    # given a configuration file with a GatorGrader check
    config = Path(
        "tests/input/yml_test_files/gatorgrade_matchfilefragment.yml"
    )
    # when parse_config is run
    output, _ = parse_config(config)
    # then the description, check name, and options appear in the GatorGrader arguments
    assert isinstance(output[0], GatorGraderCheck)
    assert output[0].gg_args == [
        "--description",
        "Complete all TODOs",
        "MatchFileFragment",
        "--fragment",
        "TODO",
        "--count",
        "0",
        "--exact",
        "--directory",
        "path/to",
        "--file",
        "file.py",
    ]


def test_parse_config_gg_check_no_file_context_contains_no_file() -> None:
    """Test to make sure checks without a file context do not have a file path in GatorGrader arguments."""
    # given a configuration file with a GatorGrader check without a file context
    config = Path(
        "tests/input/yml_test_files/gatorgrade_one_gg_check_no_file_context.yml"
    )
    # when parse_config is run
    output, _ = parse_config(config)
    # then the GatorGrader arguments do not contain a file path
    assert isinstance(output[0], GatorGraderCheck)
    assert output[0].gg_args == [
        "--description",
        "Have 8 commits",
        "CountCommits",
        "--count",
        "8",
    ]


def test_parse_config_parses_both_shell_and_gg_checks() -> None:
    """Test to make sure that both shell and GatorGrader checks are parsed."""
    # given a configuration file that contains a shell check and GatorGrader check
    config = Path("tests/input/yml_test_files/gatorgrader_both_checks.yml")
    # when parse_config is run
    output, _ = parse_config(config)
    # then the output should contain a shell check and GatorGrader check
    assert isinstance(output[0], GatorGraderCheck)
    assert isinstance(output[1], ShellCheck)


def test_parse_config_yml_file_runs_setup_shell_checks() -> None:
    """Test to make sure that a configuration file without setup commands can be parsed."""
    # given a configuration file without setup commands
    config = Path(
        "tests/input/yml_test_files/gatorgrade_no_shell_setup_check.yml"
    )
    # when parse_config run
    output, _ = parse_config(config)
    # then the output should contain the GatorGrader check
    assert isinstance(output[0], GatorGraderCheck)
    assert output[0].gg_args == [
        "--description",
        "Have 8 commits",
        "CountCommits",
        "--count",
        "8",
    ]


def test_parse_config_shell_check_contains_command() -> None:
    """Test to make sure that the command for a shell check is stored."""
    # given a configuration file with a shell check
    config = Path(
        "tests/input/yml_test_files/gatorgrade_one_shell_command_check.yml"
    )
    # when the parse_config is run
    output, _ = parse_config(config)
    # then the command should be stored in the shell check
    assert isinstance(output[0], ShellCheck)
    assert output[0].command == "mdl ."


def test_parse_config_parses_weighted_checks() -> None:
    """Test to make sure that weighted checks are parsed correctly."""
    # given a configuration file with weighted checks
    config = Path("tests/input/yml_test_files/gatorgrade_weighted_checks.yml")
    # when parse_config is run
    output, _ = parse_config(config)
    # then the weights should be parsed correctly
    assert isinstance(output[0], GatorGraderCheck)
    assert output[0].weight == 10  # noqa: PLR2004
    assert isinstance(output[1], ShellCheck)
    assert output[1].weight == 5  # noqa: PLR2004


def test_parse_config_parses_outputlimit_checks() -> None:
    """Test to make sure that checks with outputlimit are parsed correctly."""
    # given a configuration file with outputlimit checks
    config = Path("tests/input/yml_test_files/gatorgrade_outputlimit.yml")
    # when parse_config is run
    output, _ = parse_config(config)
    # then the outputlimits should be parsed correctly
    assert isinstance(output[0], ShellCheck)
    assert output[0].outputlimit == 5  # noqa: PLR2004
    assert output[0].weight == 10  # noqa: PLR2004
    assert isinstance(output[1], GatorGraderCheck)
    assert output[1].outputlimit == 25  # noqa: PLR2004


def test_parse_config_with_baseline_weight() -> None:
    """Test that baseline_weight affects checks without explicit weight."""
    # given a configuration file with checks that have no explicit weight
    config = Path("tests/test_assignment/gatorgrade.yml")
    # when parse_config is run with a non-default baseline weight
    output, _ = parse_config(config, baseline_weight=4)
    # then all checks should have weight 4
    for check in output:
        assert check.weight == 4  # noqa: PLR2004


def test_parse_config_with_baseline_weight_and_explicit_weight() -> None:
    """Test that explicit weight overrides baseline_weight."""
    # given a configuration file where some checks have explicit weights
    config = Path("tests/input/yml_test_files/gatorgrade_outputlimit.yml")
    # when parse_config is run with a non-default baseline weight
    output, _ = parse_config(config, baseline_weight=2)
    # then the check with explicit weight 10 retains it
    assert isinstance(output[0], ShellCheck)
    assert output[0].weight == 10  # noqa: PLR2004
    # and the check without explicit weight gets the baseline weight
    assert isinstance(output[1], GatorGraderCheck)
    assert output[1].weight == 2  # noqa: PLR2004


@pytest.mark.parametrize(
    "invalid_weight",
    [
        0,
        -1,
        -5,
        -100,
    ],
)
def test_parse_config_rejects_invalid_baseline_weight(
    invalid_weight: int,
) -> None:
    """Test parse_config returns error for non-positive baseline_weight."""
    config = Path("tests/test_assignment/gatorgrade.yml")
    checks, error = parse_config(config, baseline_weight=invalid_weight)
    assert checks == []
    assert error is not None
    assert "baseline_weight" in error


@pytest.mark.propertybased
@given(st.text(min_size=1, max_size=100))
def test_parse_config_invalid_yaml_returns_error_property(
    yaml_content: str,
) -> None:
    """Property: any non-empty string written as YAML returns checks+message or error."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yml", delete=False, encoding="utf-8"
    ) as f:
        f.write(yaml_content)
        temp_path = f.name
    try:
        checks, error = parse_config(Path(temp_path))
        if error is not None:
            assert checks == []
            assert isinstance(error, str)
            assert len(error) > 0
        else:
            assert len(checks) >= 0
    finally:
        Path(temp_path).unlink(missing_ok=True)


def test_reformat_yaml_data_with_empty_list() -> None:
    """Test reformat_yaml_data raises ValueError with an empty list."""
    with pytest.raises(ValueError, match="does not contain a list of checks"):
        reformat_yaml_data([])


def test_remove_empty_documents_filters_none_values() -> None:
    """Test remove_empty_documents drops empty YAML documents."""
    front_matter = {"name": "Lab"}
    checks = [{"description": "One", "command": "echo one"}]
    result = remove_empty_documents([None, front_matter, None, checks])
    assert result == [front_matter, checks]


def test_reformat_yaml_data_ignores_trailing_separator() -> None:
    """Test reformat_yaml_data ignores a trailing separator."""
    checks = [{"description": "One", "command": "echo one"}]
    result = reformat_yaml_data([checks, None])
    assert len(result) == 1
    assert result[0].check == checks[0]
    assert result[0].file_context is None


def test_reformat_yaml_data_ignores_trailing_separator_after_front_matter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test reformat_yaml_data ignores a separator after front matter."""
    calls: List[Dict[str, Any]] = []
    monkeypatch.setattr(in_file_path, "run_setup", calls.append)
    front_matter = {"setup": "echo hi"}
    checks = [{"description": "One", "command": "echo one"}]
    result = reformat_yaml_data([front_matter, checks, None])
    assert calls == [front_matter]
    assert len(result) == 1


def test_reformat_yaml_data_ignores_leading_separator_before_front_matter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test reformat_yaml_data finds front matter after an empty document."""
    calls: List[Dict[str, Any]] = []
    monkeypatch.setattr(in_file_path, "run_setup", calls.append)
    front_matter = {"setup": "echo hi"}
    checks = [{"description": "One", "command": "echo one"}]
    result = reformat_yaml_data([None, front_matter, checks])
    assert calls == [front_matter]
    assert len(result) == 1


def test_reformat_yaml_data_rejects_two_check_lists() -> None:
    """Test reformat_yaml_data rejects two lists of checks."""
    checks = [{"description": "One", "command": "echo one"}]
    with pytest.raises(ValueError, match="2 lists of checks"):
        reformat_yaml_data([checks, checks])


def test_reformat_yaml_data_rejects_sequence_front_matter() -> None:
    """Test reformat_yaml_data rejects front matter written as a list."""
    checks = [{"description": "One", "command": "echo one"}]
    with pytest.raises(ValueError, match="2 lists of checks"):
        reformat_yaml_data([["echo one"], checks])


def test_reformat_yaml_data_rejects_separators_only() -> None:
    """Test reformat_yaml_data rejects a file that contains only separators."""
    with pytest.raises(ValueError, match="does not contain a list of checks"):
        reformat_yaml_data([None, None])


def test_reformat_yaml_data_rejects_front_matter_without_checks() -> None:
    """Test reformat_yaml_data rejects front matter with no checks."""
    with pytest.raises(ValueError, match="does not contain a list of checks"):
        reformat_yaml_data([{"setup": "echo hi"}])


def test_reformat_yaml_data_rejects_non_list_checks() -> None:
    """Test reformat_yaml_data rejects checks that are not a YAML list."""
    with pytest.raises(ValueError, match="value of type str"):
        reformat_yaml_data([{"setup": "echo hi"}, "hello"])


def test_reformat_yaml_data_runs_setup_with_front_matter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test reformat_yaml_data passes the front matter to run_setup."""
    calls: List[Dict[str, Any]] = []
    monkeypatch.setattr(in_file_path, "run_setup", calls.append)
    front_matter = {"setup": "echo hi"}
    checks = [{"description": "One", "command": "echo one"}]
    result = reformat_yaml_data([front_matter, checks])
    assert calls == [front_matter]
    assert len(result) == 1
    assert result[0].check == checks[0]


def test_reformat_yaml_data_skips_setup_when_structure_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test reformat_yaml_data skips setup for an invalid structure."""
    calls: List[Dict[str, Any]] = []
    monkeypatch.setattr(in_file_path, "run_setup", calls.append)
    checks = [{"description": "One", "command": "echo one"}]
    with pytest.raises(ValueError):
        reformat_yaml_data([{"setup": "echo hi"}, checks, checks])
    assert calls == []


def test_reformat_yaml_data_does_not_modify_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test reformat_yaml_data leaves the list of YAML documents unchanged."""
    monkeypatch.setattr(in_file_path, "run_setup", lambda _: None)
    front_matter = {"setup": "echo hi"}
    checks = [{"description": "One", "command": "echo one"}]
    data = [front_matter, checks]
    reformat_yaml_data(data)
    assert data == [front_matter, checks]


def test_parse_config_trailing_separator_returns_checks(
    tmp_path: Path,
) -> None:
    """Test parse_config returns checks when a separator ends the file."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "---\n- description: A check\n  command: echo ok\n---\n"
    )
    checks, error = parse_config(config_file)
    assert error is None
    assert len(checks) == 1
    assert isinstance(checks[0], ShellCheck)
    assert checks[0].command == "echo ok"


def test_parse_config_double_separator_before_front_matter_returns_checks(
    tmp_path: Path,
) -> None:
    """Test parse_config finds front matter after a doubled separator."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "---\n---\nname: Lab\n---\n- description: A check\n  command: echo ok\n"
    )
    checks, error = parse_config(config_file)
    assert error is None
    assert len(checks) == 1
    assert isinstance(checks[0], ShellCheck)
    assert checks[0].command == "echo ok"


def _write_leading_empty_metadata_config(tmp_path: Path) -> Path:
    """Write a config with leading empty documents and metadata fields."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "---\n---\n"
        'name: "Review Lab"\n'
        'due_date: "2099-12-15T23:59:00"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: A check\n"
        "  command: echo ok\n"
    )
    return config_file


def test_get_front_matter_ignores_leading_empty_documents(
    tmp_path: Path,
) -> None:
    """Test get_front_matter skips leading empty YAML documents."""
    config_file = _write_leading_empty_metadata_config(tmp_path)
    front_matter = get_front_matter(config_file)
    assert front_matter is not None
    assert front_matter["name"] == "Review Lab"
    assert front_matter["due_date"] == "2099-12-15T23:59:00"


def test_get_project_name_ignores_leading_empty_documents(
    tmp_path: Path,
) -> None:
    """Test get_project_name preserves name after leading empty documents."""
    config_file = _write_leading_empty_metadata_config(tmp_path)
    assert get_project_name(config_file) == "Review Lab"


def test_get_due_date_ignores_leading_empty_documents(
    tmp_path: Path,
) -> None:
    """Test get_due_date preserves due_date after leading empty documents."""
    config_file = _write_leading_empty_metadata_config(tmp_path)
    due_date, error = get_due_date(config_file)
    assert error is None
    assert due_date is not None
    assert due_date.year == 2099  # noqa: PLR2004
    assert due_date.month == 12  # noqa: PLR2004
    assert due_date.day == 15  # noqa: PLR2004
    assert due_date.hour == 23  # noqa: PLR2004
    assert due_date.minute == 59  # noqa: PLR2004


def test_has_due_date_field_ignores_leading_empty_documents(
    tmp_path: Path,
) -> None:
    """Test has_due_date_field finds due_date after leading empty documents."""
    config_file = _write_leading_empty_metadata_config(tmp_path)
    assert has_due_date_field(config_file) is True


def test_get_due_date_aliases_present_ignores_leading_empty_documents(
    tmp_path: Path,
) -> None:
    """Test due date alias detection skips leading empty documents."""
    config_file = _write_leading_empty_metadata_config(tmp_path)
    assert get_due_date_aliases_present(config_file) == ["due_date"]


def test_parse_config_two_check_lists_returns_error(tmp_path: Path) -> None:
    """Test parse_config returns an error for two lists of checks."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "---\n- description: One\n  command: echo one\n"
        "---\n- description: Two\n  command: echo two\n"
    )
    checks, error = parse_config(config_file)
    assert checks == []
    assert error is not None
    assert "2 lists of checks" in error


def test_parse_config_separators_only_returns_error(tmp_path: Path) -> None:
    """Test parse_config returns an error for a file of only separators."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text("---\n---\n")
    checks, error = parse_config(config_file)
    assert checks == []
    assert error is not None
    assert "does not contain a list of checks" in error


def test_parse_config_front_matter_without_checks_returns_error(
    tmp_path: Path,
) -> None:
    """Test parse_config returns an error for front matter with no checks."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text("setup: |\n  echo hi\n")
    checks, error = parse_config(config_file)
    assert checks == []
    assert error is not None
    assert "does not contain a list of checks" in error


def test_get_project_name_returns_name_when_specified(tmp_path: Path) -> None:
    """Test get_project_name returns the name from the config front matter."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'name: "Custom Project Name"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = get_project_name(config_file)
    assert result == "Custom Project Name"


def test_get_project_name_returns_none_when_missing(tmp_path: Path) -> None:
    """Test get_project_name returns None when no name field."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = get_project_name(config_file)
    assert result is None


def test_get_project_name_returns_none_when_file_missing(
    tmp_path: Path,
) -> None:
    """Test get_project_name returns None when the file does not exist."""
    missing_file = tmp_path / "nonexistent.yml"
    result = get_project_name(missing_file)
    assert result is None


def test_get_project_name_handles_malformed_front_matter(
    tmp_path: Path,
) -> None:
    """Test get_project_name returns None for YAML with a missing closing quote."""
    config_file = tmp_path / "gatorgrade.yml"
    # name value starts with a double-quote but has no closing quote
    config_file.write_text(
        'name: "unclosed string\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = get_project_name(config_file)
    assert result is None


def test_parse_config_rejects_malformed_front_matter(
    tmp_path: Path,
) -> None:
    """Test parse_config returns error for YAML with a missing closing quote."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        'name: "unclosed string\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    checks, error = parse_config(config_file)
    assert checks == []
    assert error is not None


@pytest.mark.parametrize(
    "field_name",
    [
        "due_date",
        "duedate",
        "due",
        "date",
    ],
)
def test_get_due_date_accepts_all_aliases(
    tmp_path: Path, field_name: str
) -> None:
    """Test get_due_date accepts all supported alias field names."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        f'{field_name}: "2026-12-15"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result, _ = get_due_date(config_file)
    assert result is not None
    assert result.year == 2026  # noqa: PLR2004
    assert result.month == 12  # noqa: PLR2004
    assert result.day == 15  # noqa: PLR2004


@pytest.mark.parametrize(
    "field_name",
    [
        "due_date",
        "duedate",
        "due",
        "date",
    ],
)
def test_has_due_date_field_detects_all_aliases(
    tmp_path: Path, field_name: str
) -> None:
    """Test has_due_date_field detects all supported alias field names."""
    config_file = tmp_path / "gatorgrade.yml"
    config_file.write_text(
        f'{field_name}: "2026-12-15"\n'
        "setup: |\n"
        "  echo setup\n"
        "---\n"
        "- description: test\n"
        "  command: echo hello\n"
    )
    result = has_due_date_field(config_file)
    assert result is True
