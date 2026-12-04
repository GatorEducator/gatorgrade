"""Check the documented Python version requirement."""

import tomllib
from pathlib import Path

NEXT_MAJOR_GUARD = "<4.0"


def test_readme_matches_python_version_requirement() -> None:
    """Keep the README requirement in sync with package metadata."""
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads(
        (root / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]
    requirement = project["requires-python"]
    specifiers = requirement.replace(" ", "").split(",")
    minimums = [
        specifier.removeprefix(">=")
        for specifier in specifiers
        if specifier.startswith(">=")
    ]
    assert len(minimums) == 1, f"Expected one lower bound in {requirement!r}"
    minimum = minimums[0]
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
    readme = (root / "README.md").read_text(encoding="utf-8")
    prefix = f"{project['name']} requires Python ".casefold()
    declarations = " ".join(readme.casefold().split()).split(prefix)[1:]
    assert len(declarations) == 1 and declarations[0].startswith(
        f"{expected}."
    ), (
        f"README.md must declare Python {expected} once "
        f"to match pyproject.toml ({requirement!r})"
    )
