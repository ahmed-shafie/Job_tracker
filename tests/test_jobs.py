from aiapply_lite.core import jobs
from aiapply_lite.models import Job


def test_strip_html() -> None:
    assert jobs._strip_html("<p>Hello &amp; bye</p>") == "Hello & bye"


def test_mock_jobs_filter() -> None:
    results = jobs._fetch_mock("react", limit=10)
    assert all(isinstance(j, Job) for j in results)
    assert any("react" in j.description.lower() or "react" in j.tags for j in results)


def test_dedupe() -> None:
    a = Job("s", "1", "Engineer", "Acme", "Remote", "", "")
    b = Job("s", "2", "engineer", "acme", "Remote", "", "")
    c = Job("s", "3", "Manager", "Acme", "Remote", "", "")
    unique = jobs._dedupe([a, b, c])
    assert len(unique) == 2


def test_fetch_jobs_falls_back_to_mock(monkeypatch) -> None:
    # No sources configured -> should still return mock data, never empty.
    result = jobs.fetch_jobs("python", limit=5, sources=[])
    assert len(result) > 0


def test_location_matches_country_and_region() -> None:
    assert jobs._location_matches("Berlin, Germany", "germany")
    assert not jobs._location_matches("Berlin, Germany", "france")
    # Remote / worldwide jobs pass any country filter.
    assert jobs._location_matches("Worldwide", "germany")
    assert jobs._location_matches("Remote (EU)", "france")
    # Region names resolve to their member countries.
    assert jobs._location_matches("Amsterdam, Netherlands", "europe")
    assert not jobs._location_matches("Tokyo, Japan", "europe")


def test_location_matches_no_substring_collisions() -> None:
    # Short codes must match as whole words, not as substrings of other names.
    assert not jobs._location_matches("United States", "italy")  # "it" in "united"
    assert not jobs._location_matches("Berlin, Germany", "india")  # "in" in "berlin"
    assert not jobs._location_matches("San Francisco", "france")  # "fr" in "francisco"
    assert not jobs._location_matches("United States", "spain")  # "es" in "states"
    assert not jobs._location_matches("Berlin, Germany", "belgium")  # "be" in "berlin"
    assert not jobs._location_matches("Reuters HQ", "europe")  # "eu" in "reuters"
    # But a genuine country-code token should still match.
    assert jobs._location_matches("Mumbai, IN", "india")
    assert jobs._location_matches("London, UK", "uk")


def test_adzuna_country_code_mapping() -> None:
    assert jobs.adzuna_country_code("Germany") == "de"
    assert jobs.adzuna_country_code("United Kingdom") == "gb"
    assert jobs.adzuna_country_code("nl") == "nl"


def test_fetch_jobs_country_filter_on_mock() -> None:
    de = jobs.fetch_jobs("", limit=50, sources=["mock"], country="Germany")
    locations = {j.location for j in de}
    # Germany-specific and remote jobs remain; Netherlands-only is excluded.
    assert "Berlin, Germany" in locations
    assert "Amsterdam, Netherlands" not in locations
    assert any("remote" in loc.lower() for loc in locations)
