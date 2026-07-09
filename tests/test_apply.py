from aiapply_lite.core import apply, cv
from aiapply_lite.core.llm import OllamaClient
from aiapply_lite.models import CVProfile, Job

_OFFLINE = OllamaClient(base_url="http://127.0.0.1:9", timeout=1)


def _profile() -> CVProfile:
    return CVProfile(
        name="Ahmed Shafie",
        title="Senior Big Data Engineer",
        years_experience=17.0,
        skills=["python", "spark", "kafka"],
        email="ahmed@example.com",
        phone="+966 534 784",
        location="Riyadh, Saudi Arabia",
        links=["https://linkedin.com/in/ahmed", "https://ahmed.dev"],
    )


def _job() -> Job:
    return Job(
        source="mock",
        external_id="9",
        title="Data Platform Engineer",
        company="Delta Analytics",
        location="Amsterdam",
        url="https://example.com/apply",
        description="Build data platforms.",
    )


def test_build_autofill_fields_covers_common_ats_fields() -> None:
    fields = dict(apply.build_autofill_fields(_profile(), _job()))
    assert fields["Full name"] == "Ahmed Shafie"
    assert fields["First name"] == "Ahmed"
    assert fields["Last name"] == "Shafie"
    assert fields["Email"] == "ahmed@example.com"
    assert fields["LinkedIn"] == "https://linkedin.com/in/ahmed"
    assert fields["Website / portfolio"] == "https://ahmed.dev"
    assert "Delta Analytics" in fields["Why do you want this role?"]


def test_build_autofill_omits_empty_fields() -> None:
    minimal = CVProfile(name="Jane Doe")
    fields = dict(apply.build_autofill_fields(minimal, _job()))
    assert "Email" not in fields
    assert fields["Full name"] == "Jane Doe"


def test_format_autofill_is_line_per_field() -> None:
    text = apply.format_autofill([("Full name", "Jane Doe"), ("Email", "j@x.com")])
    assert text == "Full name: Jane Doe\nEmail: j@x.com"


def test_parse_cv_extracts_contacts() -> None:
    text = (
        "Ahmed Shafie\nSenior Big Data Engineer\n"
        "Email: ahmed@example.com | Phone: +966 534 784 123\n"
        "https://linkedin.com/in/ahmed\n"
        "10 years of experience in python and spark."
    )
    profile = cv.parse_cv(text, client=_OFFLINE)
    assert profile.email == "ahmed@example.com"
    assert "534 784" in profile.phone
    assert any("linkedin" in link for link in profile.links)
