"""Page 1: Live Threat Alerts & Analyst Triage Workflow."""
import sys
import json
import html
from pathlib import Path

for p in [Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent]:
    if (p / "core").exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st
import pandas as pd

from core.db import Database
from core.models import now_utc_iso
from core.multilingual import detect_language_and_script
from geo_mapper import extract_locations
from dashboard.provenance_banner import render_provenance_banner
from dashboard.demo_sidebar import render_demo_maintenance_sidebar
from dashboard.theme import inject_theme

st.set_page_config(page_title="Live Alerts | telegram-osint-monitor-08", page_icon="🚨", layout="wide")

# Inject Master Theme
inject_theme()

# Standard Provenance Banner
render_provenance_banner(page_title="Live Alerts", active_stream="VERIFIED-SYNTHETIC")

st.title("🚨 Live Threat Alerts & Triage Workflow")
st.caption("Actionable illegal trade detections across public broadcast channels with 5-second streaming auto-refresh.")

db = Database()

# Sidebar Filters
st.sidebar.markdown("""
<div style="padding-bottom:8px; border-bottom:1px solid #1E2B45; margin-bottom:12px;">
    <span style="font-weight:700; color:#00E5FF; font-size:12px; text-transform:uppercase; letter-spacing:0.06em;">🔍 ALERT FILTERS</span>
</div>
""", unsafe_allow_html=True)

risk_filter = st.sidebar.multiselect(
    "Risk Level", ["CRITICAL", "High", "Medium", "Low"], default=["CRITICAL", "High", "Medium"]
)
status_filter = st.sidebar.selectbox(
    "Workflow Status", ["All", "new", "reviewing", "confirmed", "false_positive"], index=0
)
category_filter = st.sidebar.selectbox(
    "Threat Category",
    ["All", "drugs", "arms", "bank_account", "atm_card", "sim_card", "fake_documents", "net_banking_kit"],
    index=0
)
auto_refresh = st.sidebar.checkbox("⚡ Auto-refresh feed (every 5s)", value=True)

# Gated Reset Demo State & Scripted Post Injection: ONLY visible when DEMO_MODE=1
render_demo_maintenance_sidebar(db)


@st.fragment(run_every=5 if auto_refresh else None)
def render_live_feed(r_filter, s_filter, c_filter):
    with db.get_connection() as conn:
        query = """
        SELECT a.*, p.channel_id, p.platform, p.message_id, p.timestamp_utc, p.raw_text, p.normalized_text, p.ingestion_source,
               p.media_path, e.evidence_id, e.current_hash, e.block_height
        FROM alerts a
        JOIN posts p ON a.post_uid = p.post_uid
        LEFT JOIN evidence e ON a.post_uid = e.post_uid
        WHERE 1=1
        """
        params = []
        if r_filter:
            placeholders = ",".join("?" for _ in r_filter)
            query += f" AND a.risk_level IN ({placeholders})"
            params.extend(r_filter)
        if s_filter != "All":
            query += " AND a.status = ?"
            params.append(s_filter)
        if c_filter != "All":
            query += " AND a.category = ?"
            params.append(c_filter)

        query += " ORDER BY a.created_at DESC LIMIT 100"
        rows = conn.execute(query, tuple(params)).fetchall()
        alerts = [dict(r) for r in rows]

    current_count = len(alerts)
    last_count = st.session_state.get("last_seen_alert_count", None)
    if last_count is not None and current_count > last_count:
        new_diff = current_count - last_count
        if new_diff == 1:
            st.toast("🚨 New threat alert received! (+1 new)", icon="⚠️")
        else:
            st.toast(f"🚨 New threat alerts received! (+{new_diff} new)", icon="⚠️")
    st.session_state["last_seen_alert_count"] = current_count

    # Group identical ad text across channels into one alert card
    grouped_cards = []
    seen_groups = {}
    for a in alerts:
        n_text = (a.get("normalized_text") or a.get("raw_text") or "").strip().lower()
        cat = a.get("category", "")
        group_key = (n_text, cat)
        if group_key not in seen_groups:
            entry = {
                "primary": a,
                "channels": [a["channel_id"]],
                "all_alerts": [a]
            }
            seen_groups[group_key] = entry
            grouped_cards.append(entry)
        else:
            entry = seen_groups[group_key]
            if a["channel_id"] not in entry["channels"]:
                entry["channels"].append(a["channel_id"])
            entry["all_alerts"].append(a)

    # Top KPI Metrics Strip
    high_count = sum(1 for a in alerts if a["risk_level"] == "High")
    med_count = sum(1 for a in alerts if a["risk_level"] == "Medium")
    new_status_count = sum(1 for a in alerts if a["status"] == "new")

    mk1, mk2, mk3, mk4 = st.columns(4)
    with mk1:
        st.metric("Total Filtered Alerts", f"{len(alerts)}")
    with mk2:
        st.metric("Critical High Risk", f"{high_count}", delta="Priority Triage", delta_color="inverse")
    with mk3:
        st.metric("Medium Risk Alerts", f"{med_count}")
    with mk4:
        st.metric("Unreviewed (New)", f"{new_status_count}", delta=f"{len(grouped_cards)} Deduplicated")

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    col_meta1, col_meta2 = st.columns([3, 1])
    with col_meta1:
        st.markdown(f"<span style='color:#94A3B8; font-size:13px;'>Showing <b>{len(alerts)}</b> raw detections grouped into <b>{len(grouped_cards)}</b> cross-channel campaigns.</span>", unsafe_allow_html=True)
    with col_meta2:
        if alerts:
            top_btn_c1, top_btn_c2 = st.columns([1, 1.2])
            with top_btn_c1:
                df_export = pd.DataFrame([{
                    "alert_id": a["alert_id"],
                    "channel": a["channel_id"],
                    "platform": a["platform"],
                    "category": a["category"],
                    "risk_level": a["risk_level"],
                    "status": a["status"],
                    "timestamp": a["timestamp_utc"],
                    "text": a["raw_text"],
                    "evidence_hash": a.get("current_hash")
                } for a in alerts])
                csv_data = df_export.to_csv(index=False).encode("utf-8")
                st.download_button("📥 Alerts (CSV)", csv_data, "threat_alerts.csv", "text/csv", use_container_width=True)
            with top_btn_c2:
                from dossier_generator import generate_case_dossier
                crit_alerts = [a for a in alerts if a.get("risk_level") in ("CRITICAL", "High")]
                target_crit = crit_alerts[0] if crit_alerts else alerts[0]
                try:
                    crit_pdf = generate_case_dossier(target_crit)
                    with open(crit_pdf, "rb") as fc:
                        crit_bytes = fc.read()
                    st.download_button(
                        "📑 Latest Critical Dossier",
                        crit_bytes,
                        file_name=f"{target_crit['alert_id']}_Critical_Dossier.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                        type="primary"
                    )
                except Exception as err:
                    st.caption(f"Dossier: {err}")

    st.divider()

    if not grouped_cards:
        st.info("No alerts found for the selected criteria.")
        return

    for card in grouped_cards:
        alert = card["primary"]
        is_crit = alert["risk_level"] in ("High", "CRITICAL")
        card_class = "threat-card-high" if is_crit else ("threat-card-med" if alert["risk_level"] == "Medium" else "threat-card-low")
        risk_color = "#FF3366" if is_crit else ("#FFAA00" if alert["risk_level"] == "Medium" else "#00ADB5")
        post_uid = alert["post_uid"]
        other_channels = [ch for ch in card["channels"] if ch != alert["channel_id"]]

        # Fetch identifiers linked to this post
        idents = db.get_post_identifiers(post_uid)
        
        # Detect language and script for forensic badge
        raw_msg = alert.get('raw_text') or ''
        lang_tag, _ = detect_language_and_script(raw_msg)
        lang_code = lang_tag.value
        lang_display = "HI-LATN" if lang_code == "HI_LATN" else lang_code
        lang_color = "#38BDF8" if lang_code == "EN" else ("#F59E0B" if lang_code == "HI" else ("#10B981" if lang_code == "HI_LATN" else "#A855F7"))
        lang_badge = f'<span style="background-color:rgba(255,255,255,0.06); color:{lang_color}; border:1px solid {lang_color}; padding:2px 7px; border-radius:4px; font-weight:700; font-size:11px; margin-right:6px;">[{lang_display}]</span>'

        # Check for Visual Payment & Image Forensics findings
        vf_badge = ""
        ocr_details = ""
        media_p = alert.get("media_path") or alert.get("image_path")
        
        qr_ident = next((i for i in idents if "QR" in i.get("type", "")), None)
        ocr_idents = [i for i in idents if "OCR" in i.get("type", "")]
        
        vf_result = None
        if media_p and Path(str(media_p)).exists():
            try:
                from visual_forensics import analyze_image
                vf_result = analyze_image(str(media_p))
            except Exception:
                pass
                
        if qr_ident or (vf_result and vf_result.get("qr_codes")):
            qr_val = ""
            payee = ""
            if vf_result and vf_result.get("qr_codes"):
                q0 = vf_result["qr_codes"][0]
                qr_val = q0.get("upi_details", {}).get("upi_id") or q0.get("payload")
                payee = q0.get("upi_details", {}).get("payee_name", "")
            elif qr_ident:
                qr_val = qr_ident["normalized_value"]
            
            p_display = f" • Payee: {payee}" if payee else ""
            vf_badge = f'<span style="background-color:rgba(245, 158, 11, 0.2); color:#FBBF24; border:1px solid #F59E0B; padding:2px 8px; border-radius:4px; font-weight:700; font-size:11px; margin-left:6px;">📸 VISUAL FORENSICS: Decoded UPI: {html.escape(str(qr_val))}{html.escape(str(p_display))}</span>'
        elif ocr_idents or (vf_result and (vf_result.get("ocr_text") or vf_result.get("identifiers", {}).get("phone_numbers"))):
            vf_badge = '<span style="background-color:rgba(245, 158, 11, 0.15); color:#FBBF24; border:1px solid rgba(245, 158, 11, 0.5); padding:2px 8px; border-radius:4px; font-weight:700; font-size:11px; margin-left:6px;">📸 VISUAL FORENSICS: OCR Evasion Detected</span>'

        ocr_txt = ""
        if vf_result and vf_result.get("ocr_text"):
            ocr_txt = vf_result["ocr_text"]
        elif "[VISUAL FORENSICS OCR]:" in (alert.get("raw_text") or ""):
            ocr_txt = alert["raw_text"].split("[VISUAL FORENSICS OCR]:")[-1].strip()
        elif "[OCR]:" in (alert.get("raw_text") or ""):
            ocr_txt = alert["raw_text"].split("[OCR]:")[-1].strip()
            
        if ocr_txt:
            ocr_details = f'''
            <details style="margin-top:8px; font-size:12px; color:#94A3B8; background:rgba(15,23,42,0.6); padding:6px 10px; border-radius:4px; border-left:3px solid #F59E0B;">
                <summary style="cursor:pointer; color:#FBBF24; font-weight:600;">📸 Decoded Image OCR Text Preview</summary>
                <div style="margin-top:6px; color:#E2E8F0; font-family:'JetBrains Mono',monospace; white-space:pre-wrap;">{html.escape(ocr_txt)}</div>
            </details>
            '''

        with st.container():
            cross_badge = ""
            if other_channels:
                cross_badge = f'<span style="background-color:rgba(255, 51, 102, 0.16); color:#FF80AA; border:1px solid rgba(255, 51, 102, 0.4); padding:2px 7px; border-radius:4px; font-weight:700; font-size:11px; margin-left:6px;">🔁 CROSS-CHANNEL (+{len(other_channels)} channels)</span>'

            # Identifiers HTML
            ident_htmls = []
            for i in idents:
                itype = i["type"]
                ival = i["normalized_value"]
                badge_class = "badge-upi" if "UPI" in itype else "badge-phone" if "Phone" in itype else "badge-crypto" if "Crypto" in itype else "badge-user"
                ident_htmls.append(f'<span class="badge-pill {badge_class}">{itype}: {html.escape(ival)}</span>')
            
            ident_block = f"<div style='margin-top:10px;'>{' '.join(ident_htmls)}</div>" if ident_htmls else ""

            # Evidence block link
            ev_html = ""
            if alert.get("current_hash"):
                ev_html = f"""
                <div style="margin-top:8px; font-size:11.5px; color:#64748B; font-family:'JetBrains Mono',monospace;">
                    🔒 Block #{alert.get('block_height')} &bull; SHA-256: <span style="color:#38BDF8;">{alert.get('current_hash')[:16]}...{alert.get('current_hash')[-8:]}</span>
                </div>
                """

            # Visual forensics badge
            vf_badge = ""
            if has_vf:
                vf_badge = '<span style="background:rgba(0,229,255,0.18); color:#00E5FF; border:1px solid #00E5FF; padding:2px 8px; border-radius:4px; font-weight:700; font-size:11px; margin-right:4px;">🖼️ VISUAL FORENSICS</span>'

            # Audio forensics badge & details
            raw_t = alert.get("raw_text") or ""
            audio_transcript = alert.get("audio_transcript") or ""
            if not audio_transcript and ("[Audio]:" in raw_t or "[audio]:" in raw_t):
                audio_transcript = raw_t.split("[Audio]:" if "[Audio]:" in raw_t else "[audio]:")[1].strip()

            audio_badge = ""
            audio_details = ""
            if audio_transcript:
                audio_badge = '<span style="background:rgba(16,185,129,0.18); color:#34D399; border:1px solid #10B981; padding:2px 8px; border-radius:4px; font-weight:700; font-size:11px; margin-right:4px;">🎙️ WHISPER AUDIO</span>'
                audio_details = f'<div style="margin-top:8px; font-size:12.5px; color:#34D399; background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.25); border-radius:6px; padding:6px 10px;"><b>🎙️ Spoken Audio (faster-whisper AI):</b> “{html.escape(audio_transcript[:180])}”</div>'

            # Locations extraction
            locs = extract_locations(raw_t + " " + audio_transcript)
            loc_pills = ""
            if locs:
                pills_html = " ".join([f'<span style="background:#1E293B; color:#38BDF8; border:1px solid #0284C7; font-size:11px; padding:2px 6px; border-radius:4px; margin-right:4px;">📍 {html.escape(l["name"])}</span>' for l in locs[:4]])
                loc_pills = f'<div style="margin-top:6px; display:flex; flex-wrap:wrap; gap:4px;">{pills_html}</div>'

            card_html = (
                f'<div class="{card_class}">'
                f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">'
                f'<div>'
                f'<span style="font-weight:700; color:#F8FAFC; font-size:13.5px;">📢 {html.escape(str(alert["channel_id"]))}</span>'
                f'<span style="color:#64748B; font-size:12px; margin: 0 4px;">&bull;</span>'
                f'<span style="color:#94A3B8; font-size:12px;">{html.escape(str(alert["platform"]))}</span>'
                f'<span style="color:#64748B; font-size:12px; margin: 0 4px;">&bull;</span>'
                f'<span style="color:#64748B; font-size:12px; font-family:\'JetBrains Mono\',monospace;">{alert["timestamp_utc"]}</span>'
                f'{cross_badge}'
                f'</div>'
                f'<div>'
                f'{lang_badge}'
                f'{vf_badge}'
                f'{audio_badge}'
                f'<span class="badge-pill badge-source">{alert["ingestion_source"]}</span>'
                f'<span style="background-color:rgba({255 if is_crit else 255 if alert["risk_level"]=="Medium" else 0}, {51 if is_crit else 170 if alert["risk_level"]=="Medium" else 173}, {102 if is_crit else 0 if alert["risk_level"]=="Medium" else 181}, 0.16); color:{risk_color}; border:1px solid {risk_color}; padding:2px 8px; border-radius:4px; font-weight:700; font-size:11px; letter-spacing:0.04em;">'
                f'[{alert["risk_level"].upper()}]'
                f'</span>'
                f'</div>'
                f'</div>'
                f'<div style="margin-top:10px; font-size:14px; color:#E2E8F0; line-height:1.45; background-color:rgba(0,0,0,0.22); padding:10px 12px; border-radius:6px; border:1px solid rgba(255,255,255,0.04);">'
                f'{html.escape(alert.get("raw_text") or "")}'
                f'</div>'
                f'{audio_details}'
                f'{loc_pills}'
                f'{ident_block}'
                f'{ocr_details}'
                f'{ev_html}'
                f'</div>'
            )
            st.markdown(card_html, unsafe_allow_html=True)

            # Triage action toolbar
            btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 2])
            with btn_col1:
                status_opts = ["new", "reviewing", "confirmed", "false_positive"]
                curr_st = alert.get("status", "new")
                st_idx = status_opts.index(curr_st) if curr_st in status_opts else 0
                new_st = st.selectbox(
                    "Status",
                    status_opts,
                    index=st_idx,
                    key=f"status_{alert['alert_id']}",
                    label_visibility="collapsed"
                )
                if new_st != alert.get("status"):
                    db.update_alert_status(alert["alert_id"], new_st, notes="Updated via Live Alerts UI")
                    st.toast(f"Updated alert {alert['alert_id']} to '{new_st}'", icon="✅")
                    st.rerun()

            with btn_col2:
                notes_val = alert.get("analyst_notes") or alert.get("notes") or ""
                notes_input = st.text_input(
                    "Triage Notes",
                    value=notes_val,
                    key=f"notes_{alert['alert_id']}",
                    placeholder="Add triage notes...",
                    label_visibility="collapsed"
                )
                if notes_input != notes_val and st.button("Save", key=f"btn_save_{alert['alert_id']}"):
                    db.update_alert_status(alert["alert_id"], alert.get("status", "new"), notes=notes_input)
                    st.toast(f"Notes saved for alert {alert['alert_id']}", icon="💾")
                    st.rerun()

            with btn_col3:
                from dossier_generator import generate_case_dossier
                try:
                    pdf_file = generate_case_dossier(alert)
                    with open(pdf_file, "rb") as f_pdf:
                        card_pdf_bytes = f_pdf.read()
                    st.download_button(
                        label="📑 Export Case Dossier (PDF)",
                        data=card_pdf_bytes,
                        file_name=f"{alert['alert_id']}_Forensic_Dossier.pdf",
                        mime="application/pdf",
                        key=f"dossier_btn_{alert['alert_id']}",
                        use_container_width=True
                    )
                except Exception as err:
                    st.caption(f"Dossier unavailable: {err}")


render_live_feed(risk_filter, status_filter, category_filter)
