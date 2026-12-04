"""Returns the list of commands to be run through gatorgrader."""

import datetime
from pathlib import Path
from typing import Any, List, Tuple

import yaml

from gatorgrade.input.checks import validate_positive_nonzero_int
from gatorgrade.input.command_line_generator import generate_checks
from gatorgrade.input.in_file_path import (
    DATA_WITH_SETUP_LENGTH,
    parse_yaml_file,
    reformat_yaml_data,
)

# importantly, note that the ordering of the front-matter field
# names inside of the DUE_DATE_ALIASES tuple is important because
# the first alias to match is the one that will be extracted;
# using the due_date alias first means that it will be the
# one given priority if more than one is found in the front-matter
# of a gatorgrade configuration file

NAME_FIELD = "name"
DUE_DATE_FIELD = "due_date"
DUE_DATE_ALIASES = (DUE_DATE_FIELD, "duedate", "due", "date")
BASELINE_WEIGHT_FIELD = "baseline_weight"
AUTO_HINT_MODEL_FIELD = "auto_hint_model"
SYSTEM_PROMPT_FILE_FIELD = "system_prompt_file"
VALIDATION_PHRASES_FILE_FIELD = "validation_phrases_file"

# environment variable that can override the default config directory
ENV_CONFIG_DIR = "GATORGRADE_CONFIG_DIR"


def _invalid_config_encoding_error(file: Path) -> str:
    """Return an actionable message for configuration files not encoded as UTF-8."""
    return (
        f"Configuration file '{file}' is not valid UTF-8. "
        "Save it using UTF-8 encoding and try again."
    )


def get_config_dir() -> Path:
    """Return the gatorgrade configuration directory.

    This is the platformdirs user config directory for gatorgrade,
    used as the default base for model storage and configuration
    files. The precedence is:

    1. $GATORGRADE_CONFIG_DIR environment variable
    2. platformdirs.user_config_dir("gatorgrade")

    Returns:
        The configuration directory path.

    """
    env_dir = __import__("os").environ.get(ENV_CONFIG_DIR)
    if env_dir:
        return Path(env_dir)
    import platformdirs  # noqa: PLC0415

    return Path(platformdirs.user_config_dir("gatorgrade", appauthor=False))


def _platform_config_dir() -> Path:
    """Return the platform-level default config directory.

    Unlike get_config_dir, this ignores the $GATORGRADE_CONFIG_DIR
    environment variable and always returns the platformdirs-based
    default. This is useful for display purposes (e.g., --version)
    so users can see the underlying default even when an override is
    active.

    Returns:
        The platform-level default config directory path.

    """
    import platformdirs  # noqa: PLC0415

    return Path(platformdirs.user_config_dir("gatorgrade", appauthor=False))


def resolve_config_path(
    filename: Path, config_dir: Path | None = None
) -> Path:
    """Resolve the actual gatorgrade.yml path using the search order.

    Search order:
    1. The specified filename in the current working directory.
    2. The specified filename inside --config-dir (if provided, or
       the default platformdirs-based config directory).

    If the filename is an absolute path, it is returned as-is.
    If the file is not found in either location, the original
    filename is returned so the caller can report a clear error.

    Args:
        filename: The config filename (from --config).
        config_dir: The config directory (from --config-dir), or None
            to use the default platformdirs-based directory.

    Returns:
        The resolved Path to the configuration file.

    """
    if filename.is_absolute():
        return filename
    # check the current working directory first
    if filename.exists():
        return filename
    # fall back to the config directory
    resolved = (config_dir or get_config_dir()) / filename
    if resolved.exists():
        return resolved
    # not found in either location; return the original name
    return filename


def get_project_name(file: Path) -> str | None:
    """Extract the optional project name from a gatorgrade YAML config file.

    The project name is specified in the front matter of the YAML file as:

        name: "Theory of Computation Final Examination"
        setup: |
          ...
        ---
        - checks...

    Args:
        file: Path to the gatorgrade YAML configuration file.

    Returns:
        The project name string if specified, or None if not present.

    """
    try:
        parsed_yaml_file = parse_yaml_file(file)
        if len(parsed_yaml_file) >= DATA_WITH_SETUP_LENGTH and isinstance(
            parsed_yaml_file[0], dict
        ):
            return parsed_yaml_file[0].get(NAME_FIELD, None)
    except (yaml.YAMLError, OSError, UnicodeError):
        pass
    return None


def get_auto_hint_model(file: Path) -> str | None:
    """Extract the optional auto-hint model spec from a gatorgrade YAML config file.

    The model is specified in the front matter of the YAML file as:

        auto_hint_model: "litert-community/SmolLM2-135M-Instruct:SmolLM2_135M_Instruct.litertlm"
        setup: |
          ...
        ---
        - checks...

    Args:
        file: Path to the gatorgrade YAML configuration file.

    Returns:
        The model spec string if specified, or None if not present.

    """
    try:
        parsed_yaml_file = parse_yaml_file(file)
        if len(parsed_yaml_file) >= DATA_WITH_SETUP_LENGTH and isinstance(
            parsed_yaml_file[0], dict
        ):
            return parsed_yaml_file[0].get(AUTO_HINT_MODEL_FIELD, None)
    except (yaml.YAMLError, OSError, UnicodeError):
        pass
    return None


def get_system_prompt_file(file: Path) -> str | None:
    """Extract the optional system prompt filename from a gatorgrade YAML config file.

    The filename is specified in the front matter of the YAML file as:

        system_prompt_file: "system_prompt.md"
        setup: |
          ...
        ---
        - checks...

    The file is resolved relative to the current working directory
    first, then falling back to the --config-dir directory if it is
    not found in the CWD.

    Args:
        file: Path to the gatorgrade YAML configuration file.

    Returns:
        The system prompt filename string if specified, or None if
        not present.

    """
    try:
        parsed_yaml_file = parse_yaml_file(file)
        if len(parsed_yaml_file) >= DATA_WITH_SETUP_LENGTH and isinstance(
            parsed_yaml_file[0], dict
        ):
            return parsed_yaml_file[0].get(SYSTEM_PROMPT_FILE_FIELD, None)
    except (yaml.YAMLError, OSError, UnicodeError):
        pass
    return None


def get_validation_phrases_file(file: Path) -> str | None:
    """Extract the optional validation phrases filename from a gatorgrade YAML config file.

    The filename is specified in the front matter of the YAML file as:

        validation_phrases_file: "quality_checks.txt"
        setup: |
          ...
        ---
        - checks...

    The file should contain one phrase per line. Each phrase is
    checked against generated hints; if any phrase is found, the
    hint is flagged as low-quality.

    Args:
        file: Path to the gatorgrade YAML configuration file.

    Returns:
        The validation phrases filename string if specified, or
        None if not present.

    """
    try:
        parsed_yaml_file = parse_yaml_file(file)
        if len(parsed_yaml_file) >= DATA_WITH_SETUP_LENGTH and isinstance(
            parsed_yaml_file[0], dict
        ):
            return parsed_yaml_file[0].get(VALIDATION_PHRASES_FILE_FIELD, None)
    except (yaml.YAMLError, OSError, UnicodeError):
        pass
    return None


def _parse_due_date_value(
    value: Any,
) -> tuple[datetime.datetime | None, str | None]:
    """Parse a due date value from the YAML front matter.

    Supports quoted strings in ISO 8601 format, unquoted YAML datetime
    objects, and unquoted YAML date objects. Timezone-aware datetimes
    are converted to naive local time on computer running gatorgrade.

    Args:
        value: The raw value from the YAML front matter.

    Returns:
        A tuple of (datetime, None) on success, or (None, error_message)
        if the value could not be parsed.

    """
    # convert the value to a datetime object, handling different
    # types of input that are permitted in the YAML front matter
    try:
        # if the value is a string, parse it as an ISO 8601 datetime string
        if isinstance(value, str):
            dt = datetime.datetime.fromisoformat(value)
        # if it could not be extracted as a string, it could
        # could be a datetime object and thus can be assigned
        elif isinstance(value, datetime.datetime):
            dt = value
        # otherwise, it could be handled as a date object,
        # and could be assigned to it directly
        elif isinstance(value, datetime.date):
            dt = datetime.datetime.combine(value, datetime.time.min)
        # some aspect of parsing did not work and thus
        # the value could not be parsed, so return an error message
        else:
            return None, (f"Unsupported due date type: {type(value).__name__}")
    # the value could not be parsed by any supported means,
    # so return an error message indicating that parsing failed
    except ValueError as e:
        return None, f"Could not parse due date: {e}"
    # convert timezone-aware datetimes to naive local time; note that
    # if this conversion is not done and the creator of the gatorgrade
    # configuration file has used a datetime with a timezone, then
    # the program will crash if two different types of datetime
    # objects (they are different types) are compared to each other
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt, None


def _get_due_date_value(
    front_matter: dict,
) -> tuple[Any | None, str | None]:
    """Find the due date value from the front matter, trying all aliases.

    Args:
        front_matter: The YAML front matter dictionary.

    Returns:
        A tuple of (raw_value, field_name) or (None, None) if no alias
        is found. The first matching alias in DUE_DATE_ALIASES is used.

    """
    # search through each of the due date aliases
    for alias in DUE_DATE_ALIASES:
        # if one of the due date aliases is found,
        # then extract it and the due date
        if alias in front_matter:
            return front_matter[alias], alias
    # there were no due dates found inside of the
    # front matter and thus no checking for due
    # dates will occur and no diagnostics will appear
    # at the end of the output to highlight project status
    # from the perspective of the due date
    return None, None


def get_due_date_aliases_present(file: Path) -> list[str]:
    """Return all due date alias field names found in the front matter.

    Args:
        file: Path to the gatorgrade YAML configuration file.

    Returns:
        A list of field names found (e.g. ["due_date", "due"]), or an
        empty list if none are present in the front matter of the YAML file.

    """
    result: list[str] = []
    try:
        # parse the YAML file using parse_yaml_file provided by gatorgrade
        parsed_yaml_file = parse_yaml_file(file)
        # if there were no due dates, then return the
        # empty result list, meaning that no due date
        # display and details will appear in the output
        if not (
            len(parsed_yaml_file) >= DATA_WITH_SETUP_LENGTH
            and isinstance(parsed_yaml_file[0], dict)
        ):
            return result
        # check for each of the due date aliases and add them to the result list
        for alias in DUE_DATE_ALIASES:
            if alias in parsed_yaml_file[0]:
                result.append(alias)
        return result
    # if there was a parsing exception, then return the
    # current state of the list, which should be empty
    except (yaml.YAMLError, OSError, UnicodeError):
        return result


def get_due_date(
    file: Path,
) -> tuple[datetime.datetime | None, str | None]:
    """Extract the optional due date from a gatorgrade YAML config file.

    The due date can be specified with any of these field names:
    due_date (recommended), duedate, due, or date.

        due_date: "2026-12-15T23:59:00"
        setup: |
          ...
        ---
        - checks...

    Both ISO 8601 datetime strings ("2026-12-15T23:59:00") and date-only
    strings ("2026-12-15") are accepted. Date-only strings are treated as
    midnight on that date. Timezone-aware datetime strings are converted
    to naive local time. If there is more than one of the approved fields
    in the front matter about the due date, then the one called "due_date"
    is used and a warning message is displayed. This warning message is
    largely for the benefit of instructors who do not create the due date
    in the front matter using the approved approach for due dates.

    Args:
        file: Path to the gatorgrade YAML configuration file.

    Returns:
        A tuple of (datetime, None) on success, (None, error_message) on
        parse failure, or (None, None) if no due date is present.

    """
    # try to parse the YAML file and extract the due date from
    # the YAML front matter; this assumes that the date must be
    # in the standard ISO 8601 format for specifying dates
    try:
        parsed_yaml_file = parse_yaml_file(file)
        if not (
            len(parsed_yaml_file) >= DATA_WITH_SETUP_LENGTH
            and isinstance(parsed_yaml_file[0], dict)
        ):
            return None, None
        value, alias = _get_due_date_value(parsed_yaml_file[0])
        if value is None:
            return None, None
        due_date, parse_error = _parse_due_date_value(value)
        if parse_error:
            return None, f"Invalid value for '{alias}': {parse_error}"
        return due_date, None
    # report the error(s) that occurred when parsing the YAML file
    except yaml.YAMLError as e:
        return None, f"Could not parse YAML front matter: {e}"
    except UnicodeError:
        return None, _invalid_config_encoding_error(file)
    except OSError as e:
        return None, f"Could not read configuration file: {e}"


def has_due_date_field(file: Path) -> bool:
    """Check whether the YAML front matter contains a due date field.

    The accepted field names are: due_date, duedate, due, and date.

    Args:
        file: Path to the gatorgrade YAML configuration file.

    Returns:
        True if any due date alias is present, False otherwise.

    """
    # determine whether or not there is any type of due
    # date inside of the front matter of the YAML file
    try:
        parsed_yaml_file = parse_yaml_file(file)
        if not (
            len(parsed_yaml_file) >= DATA_WITH_SETUP_LENGTH
            and isinstance(parsed_yaml_file[0], dict)
        ):
            return False
        return any(alias in parsed_yaml_file[0] for alias in DUE_DATE_ALIASES)
    except (yaml.YAMLError, OSError, UnicodeError):
        return False


def parse_config(
    file: Path, baseline_weight: int = 1
) -> Tuple[List[Any], str | None]:
    """Parse the input YAML file and generate specified checks.

    Args:
        file: YAML file containing gatorgrade and shell command checks
        baseline_weight: Default weight for checks that do not specify one
    Returns:
        Returns a tuple of (checks, error_message). When successful,
        checks contains the list of checks and error_message is None.
        On failure, checks is empty and error_message contains details.

    """
    # validate the baseline_weight so that it is a positive integer;
    # note that this is already checked by the validation of the
    # command-line arguments provided by the person using the program;
    # however, adding the check here in case this function is called
    # directly without going through the command-line argument validation
    error = validate_positive_nonzero_int(
        baseline_weight, BASELINE_WEIGHT_FIELD
    )
    # the baseline weight was not valid and thus this function
    # should return early with an error message
    if error:
        return [], error
    # check that the path is a file, not a directory, so that
    # accidental use of --config .gatorgrade instead of
    # --config gatorgrade.yml gives a clear error message; this
    # is critical because you cannot read a directory as a file
    # as doing so will crash the program and display a stack trace
    if file.is_dir():
        return [], f"The path {file} is a directory, not a file."
    try:
        # parse the YAML file using parse_yaml_file provided by gatorgrade
        parsed_yaml_file = parse_yaml_file(file)
        # the parsed YAML file contains some contents in a list and thus
        # the tool should generate a GatorGrader check for each element in list
        if len(parsed_yaml_file) > 0:
            # after reformatting the parse YAML file,
            # use it to generate all of the checks;
            # these will be valid checks that are now
            # ready for execution with this tool
            parse_con = generate_checks(
                reformat_yaml_data(parsed_yaml_file), baseline_weight
            )
            return parse_con, None
        # return an empty list because of the fact that the
        # parsing process did not return a list with content;
        # allow the calling function to handle the empty list
        return [], None
    except UnicodeError:
        return [], _invalid_config_encoding_error(file)
    except (
        yaml.YAMLError,
        ValueError,
        TypeError,
        IndexError,
        IsADirectoryError,
    ) as error:
        return [], str(error)
