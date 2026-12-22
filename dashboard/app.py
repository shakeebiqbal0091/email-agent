"""
Streamlit Dashboard — FTE Metrics + Approval Queue

Runs on port 8501. Connects to the FastAPI backend.

Run with:
    streamlit run dashboard/app.py
"""

import os
import requests
import pandas as pd
import plotly.express as px
import streamlit as st

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000")

st.set_page_config(
    page_title="Email Agent — FTE Dashboard",
    page_icon="📧",
    layout="wide",
)

# ─── Page Header ───────────────────────────────────────────────────────────────
st.title("📧 Autonomous Email Agent")
st.caption("Human-in-the-Loop · FTE Savings Tracker")

# ─── Auto-refresh every 60s ────────────────────────────────────────────────────
# Streamlit doesn't natively auto-refresh, but this button triggers a rerun
if st.button("🔄 Refresh"):
    st.rerun()


# ─── Helper: API calls ─────────────────────────────────────────────────────────
def get(endpoint: str) -> dict | list | None:
    try:
        r = requests.get(f"{API_BASE}{endpoint}", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.warning(f"API error ({endpoint}): {e}")
        return None


def post(endpoint: str, payload: dict) -> dict | None:
    try:
        r = requests.post(f"{API_BASE}{endpoint}", json=payload, timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Action failed: {e}")
        return None


# ─── Tab layout ────────────────────────────────────────────────────────────────
tab_fte, tab_queue, tab_all = st.tabs(
    ["📊 FTE Savings", "⚠️ Approval Queue", "📋 All Emails"]
)


# ════════════════════════════════════════════════════════════════════════════════
# TAB 1 — FTE Savings
# ════════════════════════════════════════════════════════════════════════════════
with tab_fte:
    summary = get("/fte/summary")
    logs = get("/fte/logs?limit=30")

    if summary:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("✉️ Emails Processed", f"{summary['total_emails_processed']:,}")
        col2.metric("⏱️ Minutes Saved", f"{summary['total_minutes_saved']:,.1f}")
        col3.metric("👤 FTE Saved", f"{summary['total_fte_saved']:.3f}")
        col4.metric("💰 Cost Saved (USD)", f"${summary['total_cost_saved_usd']:,.2f}")

    if logs:
        df = pd.DataFrame(logs)
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date")

        st.subheader("FTE Savings Over Time")
        fig = px.area(
            df,
            x="date",
            y="fte_saved",
            title="Daily FTE Saved",
            labels={"fte_saved": "FTE Saved", "date": "Date"},
            color_discrete_sequence=["#007bff"],
        )
        st.plotly_chart(fig, use_container_width=True)

        col_a, col_b = st.columns(2)
        with col_a:
            fig2 = px.bar(
                df, x="date", y="emails_processed",
                title="Emails Processed Per Day",
                color_discrete_sequence=["#28a745"],
            )
            st.plotly_chart(fig2, use_container_width=True)

        with col_b:
            fig3 = px.line(
                df, x="date", y="cost_saved_usd",
                title="Daily Cost Saved (USD)",
                color_discrete_sequence=["#fd7e14"],
            )
            st.plotly_chart(fig3, use_container_width=True)


# ════════════════════════════════════════════════════════════════════════════════
# TAB 2 — Approval Queue
# ════════════════════════════════════════════════════════════════════════════════
with tab_queue:
    # Deep link support: ?email_id=123 scrolls to that email
    query_params = st.query_params
    focus_id = int(query_params.get("email_id", 0))

    pending = get("/emails/pending-approval") or []

    if not pending:
        st.success("✅ No emails awaiting approval")
    else:
        st.warning(f"⚠️ {len(pending)} email(s) require your action")

        for email in pending:
            email_id = email["id"]
            is_focus = email_id == focus_id

            with st.expander(
                f"{'🔔 ' if is_focus else ''}#{email_id} · Score {email['criticality_score']}/10 · "
                f"{email['category'].upper()} · {email['subject'][:60]}",
                expanded=is_focus,
            ):
                st.markdown(f"**From:** {email['sender']}")
                st.markdown(f"**Received:** {email['received_at']}")
                st.markdown(f"**Status:** `{email['status']}`")

                # Load full detail (includes reply draft)
                detail = get(f"/emails/{email_id}")
                if detail and detail.get("reply"):
                    reply = detail["reply"]
                    st.markdown("---")
                    st.markdown("**AI Draft Reply:**")
                    st.markdown(f"*Subject:* {reply['ai_draft_subject']}")
                    st.text_area(
                        "Draft Body",
                        value=reply["ai_draft_body"],
                        height=150,
                        disabled=True,
                        key=f"draft_{email_id}",
                    )

                st.markdown("---")
                col_approve, col_edit, col_reject = st.columns(3)

                with col_approve:
                    if st.button("✅ Approve & Send", key=f"approve_{email_id}"):
                        result = post(f"/approvals/{email_id}/approve", {"approved_by": "owner"})
                        if result and result["success"]:
                            st.success("Reply sent!")
                            st.rerun()
                        else:
                            st.error("Failed to send reply")

                with col_edit:
                    with st.form(key=f"edit_form_{email_id}"):
                        edited_subject = st.text_input(
                            "Edit Subject",
                            value=reply["ai_draft_subject"] if detail and detail.get("reply") else "",
                        )
                        edited_body = st.text_area(
                            "Edit Body",
                            value=reply["ai_draft_body"] if detail and detail.get("reply") else "",
                            height=120,
                        )
                        if st.form_submit_button("✏️ Send Edited"):
                            result = post(
                                f"/approvals/{email_id}/edit",
                                {
                                    "subject": edited_subject,
                                    "body": edited_body,
                                    "approved_by": "owner",
                                },
                            )
                            if result and result["success"]:
                                st.success("Edited reply sent!")
                                st.rerun()

                with col_reject:
                    with st.form(key=f"reject_form_{email_id}"):
                        reason = st.text_input("Reason (optional)")
                        if st.form_submit_button("❌ Reject"):
                            result = post(
                                f"/approvals/{email_id}/reject",
                                {"reason": reason, "rejected_by": "owner"},
                            )
                            if result and result["success"]:
                                st.info("Reply rejected and closed")
                                st.rerun()


# ════════════════════════════════════════════════════════════════════════════════
# TAB 3 — All Emails
# ════════════════════════════════════════════════════════════════════════════════
with tab_all:
    col_status, col_cat = st.columns(2)
    with col_status:
        status_filter = st.selectbox(
            "Status",
            ["All", "received", "classified", "auto_replied", "pending_approval",
             "approved", "edited", "rejected", "failed"],
        )
    with col_cat:
        cat_filter = st.selectbox(
            "Category",
            ["All", "invoice", "complaint", "inquiry", "request", "hr", "legal", "general"],
        )

    params = []
    if status_filter != "All":
        params.append(f"status={status_filter}")
    if cat_filter != "All":
        params.append(f"category={cat_filter}")
    query = "&".join(params)

    emails_list = get(f"/emails/?{query}&limit=100") or []

    if emails_list:
        df_emails = pd.DataFrame(emails_list)
        df_emails["received_at"] = pd.to_datetime(df_emails["received_at"]).dt.strftime(
            "%Y-%m-%d %H:%M"
        )
        st.dataframe(
            df_emails[
                ["id", "sender", "subject", "category", "criticality_score",
                 "is_critical", "status", "received_at"]
            ],
            use_container_width=True,
        )
    else:
        st.info("No emails found for the selected filters")
