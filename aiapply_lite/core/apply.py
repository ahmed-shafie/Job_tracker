"""Build a copy-paste "apply kit" for a job: the fields most ATS forms ask for.

This does NOT submit applications anywhere (that would violate most job-board
ToS). It assembles the common answers from the user's profile so they can paste
them into the employer's own application form in seconds.
"""

from __future__ import annotations

from aiapply_lite.models import CVProfile, Job


def _split_name(name: str) -> tuple[str, str]:
    parts = name.split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _pick_link(links: list[str], needle: str) -> str:
    for link in links:
        if needle in link.lower():
            return link
    return ""


def build_autofill_fields(profile: CVProfile, job: Job) -> list[tuple[str, str]]:
    """Return ordered (label, value) pairs covering common ATS form fields."""
    first, last = _split_name(profile.name)
    linkedin = _pick_link(profile.links, "linkedin")
    website = next(
        (link for link in profile.links if "linkedin" not in link.lower()),
        "",
    )
    fields: list[tuple[str, str]] = [
        ("Full name", profile.name),
        ("First name", first),
        ("Last name", last),
        ("Email", profile.email),
        ("Phone", profile.phone),
        ("Location", profile.location),
        ("LinkedIn", linkedin),
        ("Website / portfolio", website),
        ("Current title", profile.title),
        ("Years of experience", _format_years(profile.years_experience)),
        ("Why do you want this role?", _why_blurb(profile, job)),
    ]
    return [(label, value) for label, value in fields if value]


def _format_years(years: float) -> str:
    if years <= 0:
        return ""
    if years == int(years):
        return f"{int(years)}"
    return f"{years:g}"


def _why_blurb(profile: CVProfile, job: Job) -> str:
    title = profile.title or "an experienced professional"
    company = job.company or "your team"
    role = job.title or "this role"
    return (
        f"As {title} with {_format_years(profile.years_experience) or 'several'} years of "
        f"experience, I'm excited about {role} at {company}. My background in "
        f"{', '.join(profile.skills[:5]) or 'this field'} aligns closely with what the role needs, "
        "and I'd bring proven, hands-on delivery to your team."
    )


def format_autofill(fields: list[tuple[str, str]]) -> str:
    """Render the fields as a single copy-paste block."""
    return "\n".join(f"{label}: {value}" for label, value in fields)
