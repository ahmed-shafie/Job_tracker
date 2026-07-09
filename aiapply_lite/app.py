"""Streamlit UI for aiapply_lite - a personal, local job-search assistant."""

from __future__ import annotations

import sys
from pathlib import Path

# `streamlit run aiapply_lite/app.py` puts this file's own directory on sys.path,
# not the repo root, so the `aiapply_lite` package would not be importable.
# Add the repo root explicitly so the app runs from anywhere.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from datetime import datetime, timezone  # noqa: E402

import streamlit as st  # noqa: E402

from aiapply_lite.config import settings  # noqa: E402
from aiapply_lite.core import apply, cv, email_sync, generate, jobs, matching, roadmap, storage  # noqa: E402
from aiapply_lite.core.company import research_company  # noqa: E402
from aiapply_lite.core.email_sync import EmailSyncError  # noqa: E402
from aiapply_lite.core.gmail_client import GmailError, gmail_available  # noqa: E402
from aiapply_lite.core.imap_client import IMAPError  # noqa: E402
from aiapply_lite.core.llm import get_client  # noqa: E402
from aiapply_lite.models import (  # noqa: E402
    APPLICATION_STATUSES,
    ApplicationRecord,
    CompanyReport,
    CVProfile,
    Job,
    MatchResult,
)


def _get_profile() -> CVProfile | None:
    if "profile" not in st.session_state:
        st.session_state["profile"] = storage.load_profile()
    return st.session_state.get("profile")


def _set_profile(profile: CVProfile) -> None:
    st.session_state["profile"] = profile
    storage.save_profile(profile)


def sidebar_status() -> None:
    st.sidebar.header("Status")
    client = get_client()
    if client.available():
        st.sidebar.success(f"Ollama online ({client.model})")
    else:
        st.sidebar.error("Ollama offline - features degrade gracefully")
    st.sidebar.caption(f"Job sources: {', '.join(settings.job_source_list)}")
    st.sidebar.caption(f"Web search: {'on' if settings.tavily_enabled else 'off'}")


def tab_cv() -> None:
    st.header("My CV")
    profile = _get_profile()
    default_text = profile.raw_text if profile else ""

    uploaded = st.file_uploader("Upload your CV (PDF or .txt)", type=["pdf", "txt"])
    if uploaded is not None:
        try:
            extracted = cv.extract_text_from_file(uploaded.getvalue(), uploaded.name)
        except cv.CVParseError as exc:
            st.error(str(exc))
        else:
            if extracted:
                default_text = extracted
                st.success(f"Loaded {len(extracted)} characters from {uploaded.name}.")
            else:
                st.warning("No text could be extracted (is the PDF a scanned image?).")

    text = st.text_area("CV / resume text", value=default_text, height=300)
    if st.button("Parse & save CV", type="primary"):
        if not text.strip():
            st.warning("Please upload or paste your CV text first.")
            return
        with st.spinner("Parsing CV..."):
            parsed = cv.parse_cv(text)
            _set_profile(parsed)
        st.success("CV parsed and saved.")

    profile = _get_profile()
    if profile:
        st.subheader("Parsed profile")
        st.write(f"**Name:** {profile.name or '-'}")
        st.write(f"**Title:** {profile.title or '-'}")
        st.write(f"**Years experience:** {profile.years_experience}")
        st.write(f"**Email:** {profile.email or '-'}")
        st.write(f"**Phone:** {profile.phone or '-'}")
        st.write(f"**Location:** {profile.location or '-'}")
        if profile.links:
            st.write(f"**Links:** {', '.join(profile.links)}")
        st.write(f"**Skills:** {', '.join(profile.skills) or '-'}")
        if profile.summary:
            st.write(f"**Summary:** {profile.summary}")


def tab_search() -> None:
    st.header("Job Search + Fit Score")
    profile = _get_profile()
    if not profile or not profile.raw_text:
        st.info("Add your CV in the 'My CV' tab first for accurate scoring.")
    col_q, col_c = st.columns([2, 1])
    query = col_q.text_input("Search jobs (role, skill, keyword)", value="python")
    country = col_c.text_input(
        "Country / region",
        value="",
        placeholder="e.g. Germany, UK, Europe",
        help="Leave blank to search everywhere. Region names like 'Europe' are supported.",
    )
    limit = st.slider("Max results", 5, 50, 20)
    if st.button("Search", type="primary"):
        with st.spinner("Fetching and scoring jobs..."):
            found = jobs.fetch_jobs(query, limit=limit, country=country)
            results = matching.score_jobs(profile or CVProfile(), found)
            st.session_state["results"] = results
        if not found:
            st.warning(
                f"No jobs matched '{country}'. Try a broader region (e.g. 'Europe') "
                "or leave the country blank."
            )
    _render_results(st.session_state.get("results", []))


def _render_results(results: list[MatchResult]) -> None:
    if not results:
        return
    st.subheader(f"{len(results)} jobs")
    for idx, res in enumerate(results):
        job = res.job
        with st.expander(f"[{res.score}%] {job.title} - {job.company} ({job.source})"):
            st.write(f"**Location:** {job.location}")
            if job.url:
                st.write(f"**Link:** {job.url}")
            st.progress(min(res.score, 100) / 100)
            st.caption(res.explanation)
            st.write(job.description[:1500] + ("..." if len(job.description) > 1500 else ""))
            cols = st.columns(3)
            if cols[0].button("Research company", key=f"co_{idx}"):
                st.session_state["selected_company"] = job.company
                st.session_state["active_tab_hint"] = "Company"
            if cols[1].button("Success roadmap", key=f"rm_{idx}"):
                st.session_state["selected_job"] = job
            if cols[2].button("Apply kit", key=f"cv_{idx}"):
                st.session_state["tailor_job"] = job

    _render_inline_roadmap()
    _render_apply_kit()


def _render_inline_roadmap() -> None:
    job = st.session_state.get("selected_job")
    if not isinstance(job, Job):
        return
    profile = _get_profile()
    if not profile:
        st.warning("Add your CV first to generate a roadmap.")
        return
    st.subheader(f"Roadmap: {job.title} @ {job.company}")
    with st.spinner("Generating roadmap..."):
        company = research_company(job.company) if job.company else None
        text = roadmap.generate_roadmap(profile, job, company)
    st.markdown(text)
    storage.save_output(f"roadmap_{job.company}_{job.title}.md", text)
    st.session_state.pop("selected_job", None)


def _render_apply_kit() -> None:
    job = st.session_state.get("tailor_job")
    if not isinstance(job, Job):
        return
    profile = _get_profile()
    if not profile:
        st.warning("Add your CV first.")
        return

    st.subheader(f"Apply kit: {job.title} @ {job.company}")
    st.caption("Everything you need to apply on the employer's own site. Nothing is submitted automatically.")

    cache_key = f"kit_{job.source}_{job.external_id}"
    if cache_key not in st.session_state:
        with st.spinner("Writing tailored resume + cover letter..."):
            resume = generate.generate_resume(profile, job)
            cover = generate.generate_cover_letter(profile, job)
        st.session_state[cache_key] = {"resume": resume, "cover": cover}
    resume = st.session_state[cache_key]["resume"]
    cover = st.session_state[cache_key]["cover"]

    if job.url:
        st.link_button("Open application page", job.url)

    doc_col, fill_col = st.columns(2)
    with doc_col:
        st.markdown("#### Tailored resume")
        st.download_button(
            "Download resume (.md)",
            resume,
            file_name=f"resume_{job.company}_{job.title}.md",
            key=f"dl_resume_{cache_key}",
        )
        with st.expander("Preview resume"):
            st.markdown(resume)
        st.markdown("#### Cover letter")
        st.download_button(
            "Download cover letter (.md)",
            cover,
            file_name=f"cover_{job.company}_{job.title}.md",
            key=f"dl_cover_{cache_key}",
        )
        with st.expander("Preview cover letter"):
            st.markdown(cover)

    with fill_col:
        st.markdown("#### Auto-fill fields")
        st.caption("Copy any field into the employer's form (hover to copy the whole block).")
        fields = apply.build_autofill_fields(profile, job)
        if fields:
            st.code(apply.format_autofill(fields), language="text")
        else:
            st.info("Add contact details to your CV to populate these.")

    st.markdown("#### Track this application")
    track_cols = st.columns([1, 2])
    status = track_cols[0].selectbox("Status", APPLICATION_STATUSES, key=f"status_{cache_key}")
    notes = track_cols[1].text_input("Notes", key=f"notes_{cache_key}")
    if st.button("Save to tracker", type="primary", key=f"save_{cache_key}"):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        existing = {r.key: r for r in storage.load_applications()}
        prior = existing.get(f"{job.source}:{job.external_id}")
        record = ApplicationRecord(
            job=job,
            status=status,
            resume=resume,
            cover_letter=cover,
            notes=notes,
            created_at=prior.created_at if prior else now,
            updated_at=now,
        )
        storage.upsert_application(record)
        st.success(f"Saved '{job.title}' to your Applications tracker ({status}).")


def tab_company() -> None:
    st.header("Company Deep-Dive")
    default = st.session_state.get("selected_company", "")
    name = st.text_input("Company name", value=str(default))
    if st.button("Research", type="primary") and name.strip():
        with st.spinner("Researching company..."):
            report: CompanyReport = research_company(name)
        st.subheader(report.company)
        st.markdown(f"**What they do**\n\n{report.what_they_do or '-'}")
        st.markdown(f"**History**\n\n{report.history or '-'}")
        st.markdown(f"**Products**\n\n{report.products or '-'}")
        st.markdown(f"**Tech stack**\n\n{report.tech_stack or '-'}")
        st.markdown(f"**Recent news**\n\n{report.recent_news or '-'}")
        if report.sources:
            st.caption("Sources: " + ", ".join(report.sources))


def _render_inbox_sync() -> None:
    """Email sync control: scan the inbox and propose status changes to confirm."""
    with st.expander("Sync from email", expanded=False):
        backend = settings.email_sync_backend
        if backend == "imap":
            st.caption(
                f"IMAP: `{settings.imap_user}` on `{settings.imap_host}` "
                f"(read-only, last {settings.imap_days} days)"
            )
        elif backend == "gmail":
            st.caption(
                f"Gmail API: `{settings.gmail_query}` (read-only, last {settings.gmail_max_results} messages)"
            )
        else:
            st.info(
                "No mailbox connected yet. Simplest option (Gmail): enable 2-Step Verification, "
                "create an **App Password** at https://myaccount.google.com/apppasswords, then set "
                "`IMAP_USER` (your address) and `IMAP_PASSWORD` (the App Password) in your `.env`. "
                "Alternatively use the Gmail API — see the README."
            )
            if not gmail_available():
                st.caption(
                    "Gmail API libraries not installed (optional): "
                    "`pip install google-api-python-client google-auth-oauthlib google-auth-httplib2`"
                )
            return
        if st.button("Scan inbox", key="email_scan"):
            try:
                with st.spinner("Reading recent emails and matching to your applications..."):
                    result = email_sync.scan_inbox()
                st.session_state["gmail_signals"] = result.signals
                st.session_state["gmail_scanned"] = result.scanned
            except (GmailError, IMAPError, EmailSyncError) as exc:
                st.error(str(exc))
                return

        signals = st.session_state.get("gmail_signals")
        if signals is not None:
            scanned = st.session_state.get("gmail_scanned", 0)
            if not signals:
                st.success(f"Scanned {scanned} emails — no new status changes detected.")
            else:
                st.write(f"Scanned {scanned} emails. Proposed updates:")
                for sig in signals:
                    st.write(
                        f"- **{sig.company}** ({sig.title}): {sig.old_status} → **{sig.new_status}** "
                        f"— _{sig.subject or sig.matched_phrase}_"
                    )
                if st.button("Apply these updates", type="primary", key="gmail_apply"):
                    updated = email_sync.apply_signals(signals)
                    st.session_state.pop("gmail_signals", None)
                    st.success(f"Updated {updated} application(s) from your inbox.")
                    st.rerun()


def tab_applications() -> None:
    st.header("Applications")
    records = storage.load_applications()
    if not records:
        st.info(
            "No tracked applications yet. Use 'Apply kit' → 'Save to tracker' on a job in the Job Search tab."
        )
        return

    by_status: dict[str, int] = {}
    for rec in records:
        by_status[rec.status] = by_status.get(rec.status, 0) + 1
    st.caption(" · ".join(f"{status}: {count}" for status, count in by_status.items()))

    _render_inbox_sync()

    changed = False
    for idx, rec in enumerate(records):
        job = rec.job
        with st.expander(f"[{rec.status}] {job.title} - {job.company}"):
            if job.location:
                st.write(f"**Location:** {job.location}")
            if job.url:
                st.link_button("Open application page", job.url)
            new_status = st.selectbox(
                "Status",
                APPLICATION_STATUSES,
                index=_status_index(rec.status),
                key=f"trk_status_{idx}",
            )
            if new_status != rec.status:
                rec.status = new_status
                rec.updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                changed = True
            if rec.notes:
                st.write(f"**Notes:** {rec.notes}")
            if rec.updated_at:
                st.caption(f"Updated {rec.updated_at}")
            if rec.resume:
                st.download_button(
                    "Download resume (.md)",
                    rec.resume,
                    file_name=f"resume_{job.company}_{job.title}.md",
                    key=f"trk_resume_{idx}",
                )
            if rec.cover_letter:
                st.download_button(
                    "Download cover letter (.md)",
                    rec.cover_letter,
                    file_name=f"cover_{job.company}_{job.title}.md",
                    key=f"trk_cover_{idx}",
                )
            if st.button("Remove", key=f"trk_remove_{idx}"):
                remaining = [r for r in records if r.key != rec.key]
                storage.save_applications(remaining)
                st.rerun()

    if changed:
        storage.save_applications(records)


def _status_index(status: str) -> int:
    try:
        return APPLICATION_STATUSES.index(status)
    except ValueError:
        return 0


def main() -> None:
    st.set_page_config(page_title="AIApply Lite", page_icon="briefcase", layout="wide")
    st.title("AIApply Lite - personal job-search assistant")
    sidebar_status()

    tabs = st.tabs(["My CV", "Job Search + Score", "Company Deep-Dive", "Applications"])
    with tabs[0]:
        tab_cv()
    with tabs[1]:
        tab_search()
    with tabs[2]:
        tab_company()
    with tabs[3]:
        tab_applications()


if __name__ == "__main__":
    main()
