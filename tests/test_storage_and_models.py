from pathlib import Path

from aiapply_lite.core import storage
from aiapply_lite.models import ApplicationRecord, CVProfile, Job


def test_profile_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage.settings, "data_dir", tmp_path)
    profile = CVProfile(
        raw_text="hi",
        name="Ada",
        title="Engineer",
        skills=["python", "sql"],
        years_experience=5.0,
    )
    storage.save_profile(profile)
    loaded = storage.load_profile()
    assert loaded is not None
    assert loaded.name == "Ada"
    assert loaded.skills == ["python", "sql"]
    assert loaded.years_experience == 5.0


def test_load_profile_missing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage.settings, "data_dir", tmp_path)
    assert storage.load_profile() is None


def test_save_output_sanitizes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage.settings, "data_dir", tmp_path)
    path = storage.save_output("road map/../x.md", "hello")
    assert path.exists()
    assert path.read_text() == "hello"


def test_cvprofile_from_dict_defaults() -> None:
    p = CVProfile.from_dict({"name": "Bob"})
    assert p.name == "Bob"
    assert p.skills == []
    assert p.years_experience == 0.0
    assert p.email == ""
    assert p.links == []


def test_cvprofile_contact_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage.settings, "data_dir", tmp_path)
    profile = CVProfile(
        name="Ada",
        email="ada@example.com",
        phone="+1 555 123 4567",
        location="Berlin",
        links=["https://linkedin.com/in/ada"],
    )
    storage.save_profile(profile)
    loaded = storage.load_profile()
    assert loaded is not None
    assert loaded.email == "ada@example.com"
    assert loaded.phone == "+1 555 123 4567"
    assert loaded.location == "Berlin"
    assert loaded.links == ["https://linkedin.com/in/ada"]


def _job(external_id: str = "1") -> Job:
    return Job(
        source="mock",
        external_id=external_id,
        title="Engineer",
        company="Acme",
        location="Berlin",
        url="https://example.com/apply",
        description="desc",
    )


def test_applications_upsert_and_load(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage.settings, "data_dir", tmp_path)
    assert storage.load_applications() == []

    rec = ApplicationRecord(job=_job("1"), status="Saved", notes="first")
    storage.upsert_application(rec)
    loaded = storage.load_applications()
    assert len(loaded) == 1
    assert loaded[0].status == "Saved"
    assert loaded[0].job.company == "Acme"

    # Upsert with the same key updates in place rather than appending.
    storage.upsert_application(ApplicationRecord(job=_job("1"), status="Applied"))
    loaded = storage.load_applications()
    assert len(loaded) == 1
    assert loaded[0].status == "Applied"

    # A different key appends a new record.
    storage.upsert_application(ApplicationRecord(job=_job("2"), status="Saved"))
    assert len(storage.load_applications()) == 2


def test_application_record_roundtrip() -> None:
    rec = ApplicationRecord(job=_job("7"), status="Interviewing", resume="R", cover_letter="C")
    restored = ApplicationRecord.from_dict(rec.to_dict())
    assert restored.status == "Interviewing"
    assert restored.resume == "R"
    assert restored.job.external_id == "7"
    assert restored.key == "mock:7"
