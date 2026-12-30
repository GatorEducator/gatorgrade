"""Tests for the classroom50 autograding result helpers."""

import datetime

import pytest

from gatorgrade.output import autograde_result
from gatorgrade.output.check_result import CheckResult

IDENTITY_ENV = {
    "CLASSROOM": "cs-principles",
    "ASSIGNMENT": "hello",
    "ASSIGNMENT_TYPE": "individual",
    "OWNER": "alice",
    "SUBMISSION_TAG": "submit/2026-06-01T14-32-05Z-a1b2c3d",
    "COMMIT_URL": "https://github.com/org/repo/commit/abc",
    "RELEASE_URL": "https://github.com/org/repo/releases/tag/submit%2Fabc",
    "REVIEW_URL": "https://github.com/org/repo/compare/base...abc",
}
FIXED_WHEN = datetime.datetime(
    2026, 6, 1, 14, 32, 1, tzinfo=datetime.timezone.utc
)


def test_resolve_autograde_identity_reads_all_values() -> None:
    """The identity dictionary maps every classroom50 environment variable."""
    identity, errors = autograde_result.resolve_autograde_identity(
        IDENTITY_ENV
    )
    assert errors == []
    assert identity == {
        "classroom": "cs-principles",
        "assignment": "hello",
        "assignment_type": "individual",
        "owner": "alice",
        "submission": "submit/2026-06-01T14-32-05Z-a1b2c3d",
        "commit": "https://github.com/org/repo/commit/abc",
        "release": "https://github.com/org/repo/releases/tag/submit%2Fabc",
        "review": "https://github.com/org/repo/compare/base...abc",
    }


def test_resolve_autograde_identity_applies_defaults() -> None:
    """Omitted review, type, and owner values fall back as documented."""
    env = dict(IDENTITY_ENV)
    del env["REVIEW_URL"]
    del env["ASSIGNMENT_TYPE"]
    del env["OWNER"]
    env["USERNAME"] = "bob"
    identity, errors = autograde_result.resolve_autograde_identity(env)
    assert errors == []
    assert identity["review"] == env["COMMIT_URL"]
    assert identity["assignment_type"] == "individual"
    assert identity["owner"] == "bob"


def test_resolve_autograde_identity_blank_owner_uses_username() -> None:
    """A blank OWNER value falls back to USERNAME."""
    env = dict(IDENTITY_ENV)
    env["OWNER"] = "   "
    env["USERNAME"] = "carol"
    identity, errors = autograde_result.resolve_autograde_identity(env)
    assert errors == []
    assert identity["owner"] == "carol"


def test_resolve_autograde_identity_reports_missing_values() -> None:
    """Missing required environment variables produce clear errors."""
    identity, errors = autograde_result.resolve_autograde_identity({})
    assert identity["classroom"] == ""
    assert len(errors) == 6  # noqa: PLR2004
    assert any("CLASSROOM" in error for error in errors)
    assert any("ASSIGNMENT" in error for error in errors)
    assert any("OWNER or USERNAME" in error for error in errors)
    assert any("SUBMISSION_TAG" in error for error in errors)
    assert any("COMMIT_URL" in error for error in errors)
    assert any("RELEASE_URL" in error for error in errors)


def test_resolve_autograde_identity_rejects_bad_submission_tag() -> None:
    """A submission tag outside the submit namespace is rejected."""
    env = dict(IDENTITY_ENV)
    env["SUBMISSION_TAG"] = "main"
    _, errors = autograde_result.resolve_autograde_identity(env)
    assert len(errors) == 1
    assert "must start with 'submit/'" in errors[0]


def test_resolve_autograde_identity_rejects_bad_assignment_type() -> None:
    """An unknown assignment type is rejected."""
    env = dict(IDENTITY_ENV)
    env["ASSIGNMENT_TYPE"] = "solo"
    _, errors = autograde_result.resolve_autograde_identity(env)
    assert len(errors) == 1
    assert "individual, group, or team" in errors[0]


def test_format_timestamp_uses_utc() -> None:
    """The timestamp formatter emits the classroom50 UTC format."""
    assert (
        autograde_result.format_timestamp(FIXED_WHEN) == "2026-06-01T14:32:01Z"
    )


def test_format_timestamp_defaults_to_now() -> None:
    """The timestamp formatter defaults to the current UTC time."""
    timestamp = autograde_result.format_timestamp()
    assert timestamp.endswith("Z")
    assert len(timestamp) == 20  # noqa: PLR2004


def test_test_name_uses_description_command_or_index() -> None:
    """Test names fall back from description to command to a generated name."""
    described = CheckResult(True, "description", None)
    commanded = CheckResult(True, "   ", None)
    commanded.run_command = "pytest tests"
    blank = CheckResult(True, "", None)
    assert autograde_result._test_name(described, 1) == "description"
    assert autograde_result._test_name(commanded, 2) == "pytest tests"
    assert autograde_result._test_name(blank, 3) == "check-3"


def test_create_autograde_result_maps_results_and_weights() -> None:
    """The payload carries schema fields, weighted totals, and test rows."""
    identity, errors = autograde_result.resolve_autograde_identity(
        IDENTITY_ENV
    )
    assert errors == []
    results = [
        CheckResult(True, "passes quietly", None, weight=10),
        CheckResult(False, "fails loudly", None, weight=5),
        CheckResult(True, "passes again", None, weight=1),
    ]
    payload = autograde_result.create_autograde_result(
        results, identity, when=FIXED_WHEN
    )
    assert payload["schema"] == "classroom50/result/v1"
    assert payload["classroom"] == "cs-principles"
    assert payload["assignment"] == "hello"
    assert payload["assignment_type"] == "individual"
    assert payload["owner"] == "alice"
    assert payload["submission"] == "submit/2026-06-01T14-32-05Z-a1b2c3d"
    assert payload["commit"] == IDENTITY_ENV["COMMIT_URL"]
    assert payload["release"] == IDENTITY_ENV["RELEASE_URL"]
    assert payload["review"] == IDENTITY_ENV["REVIEW_URL"]
    assert payload["datetime"] == "2026-06-01T14:32:01Z"
    assert payload["score"] == 11  # noqa: PLR2004
    assert payload["max-score"] == 16  # noqa: PLR2004
    assert payload["tests"] == [
        {
            "test-name": "passes quietly",
            "passed": True,
            "score": 10,
            "max-score": 10,
        },
        {
            "test-name": "fails loudly",
            "passed": False,
            "score": 0,
            "max-score": 5,
        },
        {
            "test-name": "passes again",
            "passed": True,
            "score": 1,
            "max-score": 1,
        },
    ]


def test_create_autograde_result_handles_no_checks() -> None:
    """An empty check list produces a valid vacuous result."""
    identity, _ = autograde_result.resolve_autograde_identity(IDENTITY_ENV)
    payload = autograde_result.create_autograde_result([], identity)
    assert payload["score"] == 0
    assert payload["max-score"] == 0
    assert payload["tests"] == []


def test_resolve_autograde_identity_defaults_to_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Omitting the environ argument reads the process environment."""
    for key, value in IDENTITY_ENV.items():
        monkeypatch.setenv(key, value)
    identity, errors = autograde_result.resolve_autograde_identity()
    assert errors == []
    assert identity["classroom"] == "cs-principles"
