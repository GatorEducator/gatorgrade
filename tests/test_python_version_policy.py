"""Check that the README and CI agree with the Python version requirement."""

import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROJECT_FILE = ROOT / "pyproject.toml"
WORKFLOW_FILE = ROOT / ".github" / "workflows" / "main.yml"
MINIMUM_PREFIX = ">="
NEXT_MAJOR_GUARD = "<4.0"


def _minimum_python_version(requirement: str) -> str:
    """Extract the inclusive minimum from the package requirement."""
    minimums = [
        specifier.removeprefix(MINIMUM_PREFIX)
        for specifier in requirement.replace(" ", "").split(",")
        if specifier.startswith(MINIMUM_PREFIX)
    ]
    assert len(minimums) == 1, f"Expected one lower bound in {requirement!r}"
    return minimums[0]


def test_readme_matches_python_version_requirement() -> None:
    """Keep the README requirement in sync with package metadata."""
    project = tomllib.loads(PROJECT_FILE.read_text(encoding="utf-8"))[
        "project"
    ]
    requirement = project["requires-python"]
    specifiers = requirement.replace(" ", "").split(",")
    minimum = _minimum_python_version(requirement)
    upper_bounds = [
        specifier
        for specifier in specifiers
        if specifier.startswith("<") and specifier != NEXT_MAJOR_GUARD
    ]
    assert len(upper_bounds) <= 1, f"Multiple upper bounds in {requirement!r}"
    expected = f"{minimum} or later"
    if upper_bounds:
        upper = upper_bounds[0]
        if upper.startswith("<="):
            expected += f", up to and including {upper.removeprefix('<=')}"
        else:
            expected += f", but below {upper.removeprefix('<')}"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    prefix = f"{project['name']} requires Python ".casefold()
    declarations = " ".join(readme.casefold().split()).split(prefix)[1:]
    assert len(declarations) == 1 and declarations[0].startswith(
        f"{expected}."
    ), (
        f"README.md must declare Python {expected} once "
        f"to match pyproject.toml ({requirement!r})"
    )


def test_ci_matrix_matches_minimum_python_version() -> None:
    """Require the test matrix to start at the package minimum."""
    project = tomllib.loads(PROJECT_FILE.read_text(encoding="utf-8"))[
        "project"
    ]
    minimum = _minimum_python_version(project["requires-python"])
    workflow = yaml.safe_load(WORKFLOW_FILE.read_text(encoding="utf-8"))
    versions = workflow["jobs"]["test"]["strategy"]["matrix"]["python-version"]
    assert versions, "main.yml test matrix must list Python versions"
    ci_minimum = min(
        versions, key=lambda version: tuple(map(int, version.split(".")))
    )
    assert ci_minimum == minimum, (
        f"main.yml test matrix starts at Python {ci_minimum}, "
        f"but pyproject.toml requires Python {minimum} or later"
    )
