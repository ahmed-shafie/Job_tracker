import pytest

from aiapply_lite.core import cv
from aiapply_lite.core.llm import OllamaClient

# Point at an unused port so the client is deterministically "offline",
# keeping parse_cv fast and independent of any running Ollama server.
_OFFLINE = OllamaClient(base_url="http://127.0.0.1:9", timeout=1)


def test_extract_text_from_txt() -> None:
    data = b"Senior Big Data Engineer\nPySpark, Kafka, Airflow"
    text = cv.extract_text_from_file(data, "resume.txt")
    assert "PySpark" in text


def test_extract_text_from_pdf_invalid_raises() -> None:
    with pytest.raises(cv.CVParseError):
        cv.extract_text_from_file(b"not a real pdf", "resume.pdf")


def test_parse_cv_extracts_skills_without_llm() -> None:
    text = "Big data engineer with 17+ years of experience. Skills: python, kafka, spark, sql."
    profile = cv.parse_cv(text, client=_OFFLINE)
    assert "python" in profile.skills
    assert profile.years_experience == 17.0
