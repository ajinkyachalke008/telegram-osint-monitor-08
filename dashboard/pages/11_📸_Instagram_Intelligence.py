"""Page 11: Instagram Monitor & Activity Intelligence.

Integrates upstream Instagram Monitor daemon control (localhost-only) with
document-driven activity import, data validation, timeline reconstruction,
and isolated SQLite storage.
"""
import sys
import hashlib
from pathlib import Path

for p in [Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent]:
    if (p / "core").exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import plotly.express as px

from instagram_source.service_controller import (
    get_service_status,
    start_service,
    stop_service,
    DEFAULT_HOST,
    DEFAULT_PORT,
)
from instagram_source.parser import (
    parse_instagram_monitor_csv,
    parse_meta_export_json,
)
from instagram_source.storage import InstagramStorage
from dashboard.provenance_banner import render_provenance_banner
from dashboard.theme import inject_theme

st.set_page_config(page_title="Instagram Intelligence | telegram-osint-monitor-08", page_icon="📸", layout="wide")

# Inject Master Theme
inject_theme()

# Standard Provenance Banner
render_provenance_banner(page_title="Instagram Intelligence", active_stream="AUTHORIZED-EXPORT")

st.title("📸 Instagram Monitor & Activity Intelligence")
st.caption("Authorized activity monitoring, documented export validation, account timeline reconstruction, and local Instagram Monitor daemon integration.")

storage = InstagramStorage()
status = get_service_status()

# ----------------- SECTION 1: LOCAL DAEMON LIFECYCLE -----------------
st.subheader("🖥️ Local Instagram Monitor Daemon Control")
st.caption("Standalone Flask Web Dashboard running as an isolated local daemon strictly bound to 127.0.0.1. Started only on explicit command.")

dcol1, dcol2, dcol3 = st.columns([1.5, 1, 1])

with dcol1:
    status_color = "#34D399" if status["status"] == "RUNNING" else ("#FBBF24" if status["status"] == "STARTING" else "#94A3B8")
    st.markdown(f"""
    <div class="intel-card" style="padding:14px 18px; margin-bottom:10px;">
        <div style="font-size:12px; color:#94A3B8; margin-bottom:4px;">
            <b>SERVICE STATUS:</b> <span style="color:{status_color}; font-weight:700;">{status['status']}</span>
        </div>
        <div style="font-size:13px; color:#E2E8F0; margin-bottom:6px;">
            {status['status_text']}
        </div>
        <div style="display:flex; gap:12px; font-size:11.5px; color:#64748B;">
            <span>Host: <code>{status['host']}</code></span>
            <span>Port: <code>{status['port']}</code></span>
            <span>Submodule: <code>{'Available' if status['script_exists'] else 'Missing'}</code></span>
        </div>
    </div>
    """, unsafe_allow_html=True)

with dcol2:
    st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
    if not status["is_running"]:
        if st.button("▶️ Start Local Monitor", use_container_width=True, type="primary"):
            success, msg = start_service()
            if success:
                st.toast(msg, icon="🚀")
            else:
                st.error(msg)
            st.rerun()
    else:
        if st.button("⏹️ Stop Local Monitor", use_container_width=True):
            success, msg = stop_service()
            if success:
                st.toast(msg, icon="🛑")
            else:
                st.error(msg)
            st.rerun()

    if status["is_running"]:
        st.link_button("🌐 Open in New Tab", status["url"], use_container_width=True)

with dcol3:
    st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
    embed_dashboard = st.checkbox("Embed Upstream Control Panel (`127.0.0.1:8000`)", value=True, disabled=not status["is_running"])
    if not status["is_running"]:
        st.info("Start the local service to enable interactive dashboard controls.")
    else:
        st.success("Daemon responsive on localhost.")

# Embedded Flask Dashboard View
if embed_dashboard and status["is_running"]:
    st.markdown("##### Upstream Flask Control Panel (`127.0.0.1:8000`) — misiektoja/instagram_monitor")
    components.iframe(status["url"], height=680, scrolling=True)

# ----------------- SECTION 2: AUTHORIZED-USE POLICY NOTICE -----------------
st.markdown("""
<div style="background-color:#0C1220; border:1px solid #1E2B45; border-radius:6px; padding:10px 14px; font-size:12px; margin: 12px 0 16px 0; color:#94A3B8;">
    🛡️ <b>Authorized-Use Policy:</b> This module operates strictly on accounts owned by the investigation team or for which explicit authorization exists, and on legitimate documented data exports. It does not perform unauthorized private data extraction, DM interception, credential scraping, or challenge-bypass automation.
</div>
""", unsafe_allow_html=True)

# ----------------- SECTION 3: TOP KPI SUMMARY -----------------
kpis = storage.get_kpis()
kcol1, kcol2, kcol3, kcol4 = st.columns(4)
with kcol1:
    st.metric("Monitored Accounts", f"{kpis['total_accounts']} Accounts", delta="Isolated Ledger")
with kcol2:
    st.metric("Logged Activity Events", f"{kpis['total_events']:,}", delta=f"{kpis['total_import_batches']} Batches")
with kcol3:
    st.metric("Content Items (Posts/Stories)", f"{kpis['total_content_items']:,}")
with kcol4:
    st.metric("Network Shifts (Followers)", f"{kpis['total_network_changes']:,}")

st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

# ----------------- SECTION 4: TACTICAL WORKBENCH TABS -----------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📥 Activity Import & Data Validation",
    "📈 Activity Timeline & Trends",
    "📋 Forensic Event Ledger",
    "🗄️ Import History & Provenance",
    "📸 Visual Payment & QR Forensics",
])

with tab1:
    st.subheader("Import Documented Instagram Activity Export")
    st.caption("Upload activity CSV files generated by Instagram Monitor or official Meta account data JSON downloads.")

    icol1, icol2 = st.columns([1, 1], gap="medium")

    with icol1:
        uploaded_file = st.file_uploader(
            "Upload Activity Log File",
            type=["csv", "json"],
            help="Supports Instagram Monitor CSV logs (Date, Type, Old, New) or Meta JSON exports."
        )

        account_input = st.text_input("Target Account Handle", value="", placeholder="e.g. target_seller_classifieds")

        st.markdown("---")
        st.markdown("##### Quick Demo / Offline Evaluation Fixture")
        sample_path = Path("sample_data/sample_instagram_activity.csv")
        load_sample = st.button("Load Pre-Packaged Demo Activity Fixture", use_container_width=True)

    with icol2:
        st.markdown("##### Import Preview & Pre-Flight Validation")
        file_to_parse = None
        source_name = ""
        source_bytes = b""

        if uploaded_file is not None:
            source_bytes = uploaded_file.getvalue()
            source_name = uploaded_file.name
            file_to_parse = source_bytes.decode("utf-8", errors="replace")
        elif load_sample and sample_path.exists():
            source_bytes = sample_path.read_bytes()
            source_name = sample_path.name
            file_to_parse = source_bytes.decode("utf-8", errors="replace")
            account_input = account_input or "target_classifieds_demo"

        if file_to_parse:
            file_hash = hashlib.sha256(source_bytes).hexdigest()
            # Parse based on extension
            if source_name.lower().endswith(".json"):
                records, parse_summary = parse_meta_export_json(file_to_parse, target_account=account_input or "authorized_account", source_filename=source_name)
            else:
                records, parse_summary = parse_instagram_monitor_csv(file_to_parse, target_account=account_input or "authorized_account", source_filename=source_name)

            if "error" in parse_summary:
                st.error(f"Validation Failure: {parse_summary['error']}")
            else:
                st.success(f"✅ Pre-Flight Validated: {parse_summary['total_parsed']} valid events recognized ({parse_summary['format']}).")
                
                df_prev = pd.DataFrame(records[:8])
                if not df_prev.empty:
                    st.dataframe(df_prev[["event_type", "category", "timestamp_utc", "old_value", "new_value"]], use_container_width=True, hide_index=True)

                if st.button("💾 Ingest Records into Isolated Instagram Ledger", use_container_width=True, type="primary"):
                    target_act = account_input.strip() or parse_summary.get("account", "unknown_account")
                    inserted, is_dup, msg = storage.import_records(
                        records=records,
                        filename=source_name,
                        file_sha256=file_hash,
                        target_account=target_act,
                        source_type=parse_summary["format"]
                    )
                    if is_dup:
                        st.warning(msg)
                    else:
                        st.success(msg)
                        st.rerun()
        else:
            st.info("Upload an activity file on the left or click 'Load Pre-Packaged Demo Activity Fixture' to test.")

with tab2:
    st.subheader("Chronological Event Distribution")
    st.caption("Temporal pattern analysis of target profile updates, media uploads, and metric shifts.")

    monitored_accounts = ["All Accounts"] + storage.get_monitored_accounts()
    sel_acc = st.selectbox("Filter by Account", monitored_accounts, key="timeline_acc_select")

    timeline_data = storage.get_timeline(target_account=sel_acc)
    category_data = storage.get_category_distribution(target_account=sel_acc)

    if not timeline_data:
        st.info("No activity records available. Import records in Tab 1 first.")
    else:
        df_time = pd.DataFrame(timeline_data)
        fig_time = px.bar(
            df_time,
            x="event_date",
            y="count",
            color="category",
            color_discrete_map={
                "CONTENT_POST": "#00ADB5",
                "STORY_ITEM": "#00E5FF",
                "PROFILE_UPDATE": "#FF3366",
                "NETWORK_RELATION": "#FFD369",
                "PROFILE_METRIC": "#3B82F6",
                "GENERAL_ACTIVITY": "#94A3B8",
            },
            template="plotly_dark",
            title="Activity Frequency by Date and Event Classification",
            labels={"event_date": "Date (UTC)", "count": "Events Logged", "category": "Classification"}
        )
        fig_time.update_layout(
            paper_bgcolor="#0A0F1D",
            plot_bgcolor="#0A0F1D",
            margin=dict(l=20, r=20, t=40, b=20),
            height=360,
            font=dict(family="Inter, -apple-system, sans-serif", color="#E2E8F0"),
        )
        st.plotly_chart(fig_time, use_container_width=True)

        if category_data:
            df_cat = pd.DataFrame(category_data)
            fig_cat = px.pie(
                df_cat,
                names="category",
                values="count",
                template="plotly_dark",
                title="Proportional Event Breakdown",
                color="category",
                color_discrete_map={
                    "CONTENT_POST": "#00ADB5",
                    "STORY_ITEM": "#00E5FF",
                    "PROFILE_UPDATE": "#FF3366",
                    "NETWORK_RELATION": "#FFD369",
                    "PROFILE_METRIC": "#3B82F6",
                }
            )
            fig_cat.update_layout(
                paper_bgcolor="#0A0F1D",
                plot_bgcolor="#0A0F1D",
                margin=dict(l=20, r=20, t=40, b=20),
                height=300,
                font=dict(family="Inter, -apple-system, sans-serif", color="#E2E8F0"),
            )
            st.plotly_chart(fig_cat, use_container_width=True)

with tab3:
    st.subheader("Forensic Event Ledger")
    st.caption("Normalized event ledger records showing exact timestamps, old vs new state changes, and validation status.")

    monitored_accounts_tab3 = ["All Accounts"] + storage.get_monitored_accounts()
    fcol1, fcol2 = st.columns([1, 1])
    with fcol1:
        f_acc = st.selectbox("Target Account", monitored_accounts_tab3, key="ledger_acc_select")
    with fcol2:
        f_cat = st.selectbox("Category Filter", ["All Categories", "CONTENT_POST", "STORY_ITEM", "PROFILE_UPDATE", "NETWORK_RELATION", "PROFILE_METRIC"], key="ledger_cat_select")

    events = storage.get_events(target_account=f_acc, category=f_cat, limit=150)
    if not events:
        st.info("No events match the selected criteria.")
    else:
        df_events = pd.DataFrame(events)
        display_cols = ["event_id", "target_account", "event_type", "category", "timestamp_utc", "old_value", "new_value", "validation_status"]
        st.dataframe(df_events[display_cols], use_container_width=True, hide_index=True)

with tab4:
    st.subheader("Import Batch History & Provenance")
    st.caption("Audit trail of all processed exports with cryptographic SHA-256 hashes and timestamp provenance.")

    batches = storage.get_batches()
    if not batches:
        st.info("No import batches recorded yet.")
    else:
        df_batches = pd.DataFrame(batches)
        st.dataframe(df_batches[["batch_id", "filename", "file_sha256", "target_account", "imported_at_utc", "record_count", "source_type"]], use_container_width=True, hide_index=True)

with tab5:
    st.subheader("Visual Payment & Image Forensics Scanner")
    st.caption("Offline neural OCR (EasyOCR) & QR Payment Decoder (QReader + OpenCV) extracting hidden UPI IDs, payee names, phone numbers, crypto wallets, and Telegram redirects.")

    vcol1, vcol2 = st.columns([1, 1], gap="medium")

    with vcol1:
        st.markdown("##### 1. Select or Upload Media Image")
        vf_upload = st.file_uploader("Upload Image/Flyer (JPG, PNG)", type=["jpg", "jpeg", "png", "webp"], key="vf_image_uploader")

        st.markdown("---")
        st.markdown("##### Or Test with Pre-Generated Forensic Fixture")
        test_fixture_path = Path("data/forensic_tests/synthetic_mule_flyer.png")
        use_fixture = st.button("Load Synthetic Mule Syndicate Payment Flyer", use_container_width=True)

        img_target_path = None
        if vf_upload is not None:
            temp_dir = Path("data/forensic_uploads")
            temp_dir.mkdir(parents=True, exist_ok=True)
            img_target_path = temp_dir / vf_upload.name
            img_target_path.write_bytes(vf_upload.getvalue())
            st.image(vf_upload.getvalue(), caption=f"Uploaded: {vf_upload.name}", use_column_width=True)
        elif use_fixture and test_fixture_path.exists():
            img_target_path = test_fixture_path
            st.image(str(test_fixture_path), caption="Pre-Packaged Forensic Test Flyer (UPI QR + Hidden Text)", use_column_width=True)

    with vcol2:
        st.markdown("##### 2. Forensics Decoding Engine Output")
        if img_target_path and img_target_path.exists():
            with st.spinner("Executing EasyOCR & QR payment detection..."):
                try:
                    from visual_forensics import analyze_image
                    vf_result = analyze_image(str(img_target_path))
                    qrs = vf_result.get("qr_codes", [])
                    ocr_text = vf_result.get("ocr_text", "")
                    vis_ids = vf_result.get("identifiers", {})

                    # Determine tags & risk escalation
                    has_upi_qr = any("upi://" in q.get("payload", "").lower() for q in qrs)
                    has_hidden_contact = bool(vis_ids.get("phone_numbers") or vis_ids.get("telegram_handles"))

                    risk_badge = "CRITICAL" if (has_upi_qr or has_hidden_contact) else "INFO"
                    badge_color = "#FF3366" if (has_upi_qr or has_hidden_contact) else "#00ADB5"

                    st.markdown(f"""
                    <div class="intel-card" style="padding:14px; margin-bottom:12px; background:rgba(245, 158, 11, 0.08); border:1px solid #F59E0B;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                            <span style="font-weight:700; color:#FBBF24; font-size:13px;">📸 Visual Forensics Extraction Summary</span>
                            <span style="background-color:rgba(255, 51, 102, 0.2); color:{badge_color}; border:1px solid {badge_color}; padding:2px 8px; border-radius:4px; font-weight:700; font-size:11px;">
                                [{risk_badge}]
                            </span>
                        </div>
                        <div style="font-size:12px; color:#E2E8F0; line-height:1.6;">
                            <b>QR Codes Decoded:</b> {len(qrs)}<br>
                            <b>OCR Text Length:</b> {len(ocr_text)} characters<br>
                            <b>Visual Identifiers:</b> {sum(len(v) for v in vis_ids.values() if isinstance(v, list)) // 2} entities seized
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    if qrs:
                        st.markdown("###### 💳 Decoded UPI QR Codes")
                        for idx, qr in enumerate(qrs, 1):
                            upi_det = qr.get("upi_details", {})
                            st.success(f"**QR #{idx}:** UPI ID: `{upi_det.get('upi_id', 'N/A')}` | Payee: **{upi_det.get('payee_name', 'N/A')}**")
                            st.caption(f"Raw URI: `{qr.get('payload')}`")

                    st.markdown("###### 🔍 Extracted Contact & Wallet Identifiers")
                    id_cols = st.columns(2)
                    with id_cols[0]:
                        st.markdown("**Indian Phone Numbers:**")
                        phones = vis_ids.get("phone_numbers", [])
                        if phones:
                            for p in phones:
                                st.code(p, language="text")
                        else:
                            st.caption("None detected")

                        st.markdown("**Telegram Handles:**")
                        handles = vis_ids.get("telegram_handles", [])
                        if handles:
                            for h in handles:
                                st.code(f"@{h}" if not h.startswith("@") else h, language="text")
                        else:
                            st.caption("None detected")

                    with id_cols[1]:
                        st.markdown("**UPI Payment IDs:**")
                        upis = vis_ids.get("upi_ids", [])
                        if upis:
                            for u in upis:
                                st.code(u, language="text")
                        else:
                            st.caption("None detected")

                        st.markdown("**Crypto Wallets:**")
                        cryptos = vis_ids.get("crypto_wallets", [])
                        if cryptos:
                            for c in cryptos:
                                st.code(c, language="text")
                        else:
                            st.caption("None detected")

                    if ocr_text:
                        st.markdown("###### 📝 Full Image OCR Text")
                        st.text_area("OCR Corpus", ocr_text, height=120, disabled=True, label_visibility="collapsed")
                except Exception as e:
                    st.error(f"Error during visual forensics analysis: {e}")
        else:
            st.info("Upload an image or click 'Load Synthetic Mule Syndicate Payment Flyer' to run visual forensics.")
