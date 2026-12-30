"""Build classroom50/result/v1 autograding JSON payloads."""

import datetime
import os
from typing import Any, Mapping, Sequence

from gatorgrade.output.check_result import CheckResult

RESULT_SCHEMA = "classroom50/result/v1"
DEFAULT_ASSIGNMENT_TYPE = "individual"
VALID_ASSIGNMENT_TYPES = ("individual", "group", "team")
SUBMISSION_TAG_PREFIX = "submit/"
DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

ENV_CLASSROOM = "CLASSROOM"
ENV_ASSIGNMENT = "ASSIGNMENT"
ENV_ASSIGNMENT_TYPE = "ASSIGNMENT_TYPE"
ENV_OWNER = "OWNER"
ENV_USERNAME = "USERNAME"
ENV_SUBMISSION_TAG = "SUBMISSION_TAG"
ENV_COMMIT_URL = "COMMIT_URL"
ENV_RELEASE_URL = "RELEASE_URL"
ENV_REVIEW_URL = "REVIEW_URL"

FLAG_LABEL = "The --autograde-result flag"
MISSING_ENV_FMT = "{} requires the {} environment variable."
MISSING_OWNER_MSG = (
    FLAG_LABEL + " requires the OWNER or USERNAME environment variable."
)
SUBMISSION_TAG_ERR_FMT = (
    "The SUBMISSION_TAG environment variable must start with"
    " 'submit/', got '{}'."
)
ASSIGNMENT_TYPE_ERR_FMT = (
    "The ASSIGNMENT_TYPE environment variable must be one of"
    " individual, group, or team, got '{}'."
)


def resolve_autograde_identity(
    environ: Mapping[str, str] | None = None,
) -> tuple[dict[str, str], list[str]]:
    """Read the classroom50 identity fields from the environment.

    Returns a tuple of the identity dictionary and a list of validation
    error messages. The identity dictionary has every expected key and the
    error list is empty when all required variables are present and valid.
    """
    env = os.environ if environ is None else environ
    errors: list[str] = []
    classroom = env.get(ENV_CLASSROOM, "").strip()
    assignment = env.get(ENV_ASSIGNMENT, "").strip()
    assignment_type = (
        env.get(ENV_ASSIGNMENT_TYPE, "").strip() or DEFAULT_ASSIGNMENT_TYPE
    )
    owner = (env.get(ENV_OWNER, "") or "").strip() or (
        env.get(ENV_USERNAME, "") or ""
    ).strip()
    submission = env.get(ENV_SUBMISSION_TAG, "").strip()
    commit = env.get(ENV_COMMIT_URL, "").strip()
    release = env.get(ENV_RELEASE_URL, "").strip()
    review = env.get(ENV_REVIEW_URL, "").strip() or commit
    if not classroom:
        errors.append(MISSING_ENV_FMT.format(FLAG_LABEL, ENV_CLASSROOM))
    if not assignment:
        errors.append(MISSING_ENV_FMT.format(FLAG_LABEL, ENV_ASSIGNMENT))
    if not owner:
        errors.append(MISSING_OWNER_MSG)
    if not submission:
        errors.append(MISSING_ENV_FMT.format(FLAG_LABEL, ENV_SUBMISSION_TAG))
    elif not submission.startswith(SUBMISSION_TAG_PREFIX):
        errors.append(SUBMISSION_TAG_ERR_FMT.format(submission))
    if not commit:
        errors.append(MISSING_ENV_FMT.format(FLAG_LABEL, ENV_COMMIT_URL))
    if not release:
        errors.append(MISSING_ENV_FMT.format(FLAG_LABEL, ENV_RELEASE_URL))
    if assignment_type not in VALID_ASSIGNMENT_TYPES:
        errors.append(ASSIGNMENT_TYPE_ERR_FMT.format(assignment_type))
    identity = {
        "classroom": classroom,
        "assignment": assignment,
        "assignment_type": assignment_type,
        "owner": owner,
        "submission": submission,
        "commit": commit,
        "release": release,
        "review": review,
    }
    return identity, errors


def format_timestamp(when: datetime.datetime | None = None) -> str:
    """Format a UTC timestamp for the classroom50 result contract."""
    moment = when or datetime.datetime.now(datetime.timezone.utc)
    return moment.astimezone(datetime.timezone.utc).strftime(DATETIME_FORMAT)


def _test_name(result: CheckResult, index: int) -> str:
    """Choose a non-empty test name for one check result."""
    description = (result.description or "").strip()
    if description:
        return description
    command = getattr(result, "run_command", "")
    if command and command.strip():
        return command.strip()
    return f"check-{index}"


def create_autograde_result(
    check_results: Sequence[CheckResult],
    identity: Mapping[str, str],
    when: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Create a classroom50/result/v1 payload from check results."""
    tests: list[dict[str, Any]] = []
    for index, result in enumerate(check_results, start=1):
        weight = int(result.weight)
        passed = bool(result.passed)
        tests.append(
            {
                "test-name": _test_name(result, index),
                "passed": passed,
                "score": weight if passed else 0,
                "max-score": weight,
            }
        )
    return {
        "schema": RESULT_SCHEMA,
        "classroom": identity["classroom"],
        "assignment": identity["assignment"],
        "assignment_type": identity["assignment_type"],
        "owner": identity["owner"],
        "submission": identity["submission"],
        "commit": identity["commit"],
        "release": identity["release"],
        "review": identity["review"],
        "datetime": format_timestamp(when),
        "score": sum(int(test["score"]) for test in tests),
        "max-score": sum(int(test["max-score"]) for test in tests),
        "tests": tests,
    }
