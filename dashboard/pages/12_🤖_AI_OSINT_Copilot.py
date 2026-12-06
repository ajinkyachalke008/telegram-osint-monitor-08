"""AI OSINT Copilot — Streamlit Intelligence Interface.

Natural language forensic query interface powered by OpenRouter LLM and RAG retrieval
over captured Telegram, Instagram, and darknet intelligence databases.
Supports both English and Hindi inquiries for Rajasthan Police SOG/ATS Cyber Crime Unit.
"""

import sys
import os
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
from ai_service import generate_copilot_response, OPENROUTER_MODEL, search_osint_database
from dossier_generator import generate_case_dossier

st.set_page_config(
    page_title="AI OSINT Copilot | Cyber Crime Division",
    page_icon="🤖",
    layout="wide"
)

# Custom Styling for Cyber Dark Mode
st.markdown("""
<style>
    .copilot-header {
        background: linear-gradient(90deg, #0F172A 0%, #1E293B 100%);
        border: 1px solid #00ADB5;
        border-radius: 10px;
        padding: 16px 20px;
        margin-bottom: 20px;
    }
    .copilot-badge {
        font-size: 11px;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 12px;
        background: rgba(0, 173, 181, 0.15);
        color: #00ADB5;
        border: 1px solid rgba(0, 173, 181, 0.4);
    }
    .source-card {
        background: #131B2E;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 12px 14px;
        margin-bottom: 8px;
    }
    .upi-pill {
        background: rgba(56, 189, 248, 0.15);
        color: #38BDF8;
        padding: 2px 8px;
        border-radius: 4px;
        font-family: monospace;
        font-size: 12px;
    }
</style>
""", unsafe_allow_html=True)

# Header Banner
st.markdown(f"""
<div class="copilot-header">
    <div style="display:flex; justify-content:space-between; align-items:center;">
        <div>
            <h2 style="margin:0; color:#38BDF8; font-size:24px;">🤖 OSINT AI Copilot · Cyber Intelligence Assistant</h2>
            <p style="margin:4px 0 0 0; color:#94A3B8; font-size:13px;">
                State Police Cyber Crime Division & ATS/SOG · Section 94 BNSS Legal Intelligence & RAG Retrieval
            </p>
        </div>
        <div style="text-align:right;">
            <span class="copilot-badge">🟢 Engine: {OPENROUTER_MODEL}</span>
            <div style="font-size:11px; color:#64748B; margin-top:4px;">BSA 2023 Tamper-Evident RAG</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.header("⚙️ Copilot Controls")
    st.markdown("**Language Support:** English & हिन्दी (Devanagari/Hinglish)")
    
    st.subheader("💡 Quick Prompt Templates")
    templates = [
        "Select a template...",
        "Show all high-risk mule accounts and linked UPI IDs",
        "फर्जी सिम कार्ड और म्यूल बैंक खातों से जुड़े सभी अलर्ट दिखाएं",
        "Which Telegram channels operate P2P and cashout rackets?",
        "राजस्थान में ICICI और Axis Bank के कौन से UPI खाते संदिग्ध हैं?",
        "List actionable evidence for Section 94 BNSS debit freeze notice",
        "Summarize visual payment forensics and QR code scam detections"
    ]
    selected_template = st.selectbox("Insert Prompt Template", templates, index=0)
    
    st.divider()
    st.subheader("📊 RAG Intelligence Scope")
    st.caption("Indexed Databases:")
    st.markdown("""
    - `data/demo.db` (Primary Alerts & Posts)
    - `data/osint_monitor.db` (Operational OSINT)
    - `VF_CASES_REGISTRY` (Live Visual QR Scans)
    """)
    
    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# Initialize Chat History
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "**Welcome, Investigating Officer.**\n\n"
                "I am your **OSINT AI Copilot** connected to Rajasthan Police Cyber Division's real-time "
                "intelligence repository and Section 94 BNSS statutory directory.\n\n"
                "You can ask me questions in **English or हिन्दी** about:\n"
                "- High-risk mule current accounts and recruited VPAs (`@okaxis`, `@okicici`, `@ybl`)\n"
                "- Pre-activated SIM distribution channels and syndicate recruiters\n"
                "- Visual payment flyer forensics and decoded QR code payment routes\n"
                "- Automated Section 94 BNSS bank freeze dossier recommendations\n\n"
                "*Select a quick prompt from the sidebar or enter your inquiry below.*"
            ),
            "sources": [],
            "model_used": OPENROUTER_MODEL
        }
    ]

# Render Message Stream
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        
        # Display Sources if available
        sources = msg.get("sources", [])
        if sources:
            with st.expander(f"🔍 Verified Intelligence Evidence Sources ({len(sources)} Records Retrieved)", expanded=False):
                for s in sources:
                    c_id = s.get("case_id", "REF-ALERT")
                    cat = s.get("category", "CYBER_FRAUD")
                    risk = s.get("risk_level", "HIGH")
                    chan = s.get("channel_id", "Unknown")
                    upis = s.get("upi_ids", [])
                    raw_text = s.get("raw_text", "")[:180]
                    
                    st.markdown(f"""
                    <div class="source-card">
                        <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                            <strong style="color:#38BDF8;">[{c_id}] {chan}</strong>
                            <span style="color:#EF4444; font-weight:bold; font-size:12px;">{risk} · {cat}</span>
                        </div>
                        <div style="font-size:12px; color:#CBD5E1; margin-bottom:6px;">
                            {raw_text}...
                        </div>
                        <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
                            <span style="font-size:11px; color:#94A3B8;">UPI VPAs:</span>
                            {''.join([f'<span class="upi-pill">{u}</span>' for u in upis]) if upis else '<span style="font-size:11px; color:#64748B;">None</span>'}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # 1-Click Dossier Export Button for this retrieved case
                    col1, col2 = st.columns([1, 4])
                    with col1:
                        if st.button(f"📑 Freeze Notice ({c_id})", key=f"btn_{c_id}_{msg.get('model_used','')}"):
                            try:
                                pdf_path = generate_case_dossier(s, output_dir=ROOT_DIR / "dossiers")
                                pdf_bytes = Path(pdf_path).read_bytes()
                                st.download_button(
                                    label=f"⬇️ Download {c_id} PDF",
                                    data=pdf_bytes,
                                    file_name=Path(pdf_path).name,
                                    mime="application/pdf",
                                    key=f"dl_{c_id}"
                                )
                                st.success(f"Generated: {Path(pdf_path).name}")
                            except Exception as e:
                                st.error(f"Dossier generation failed: {e}")

# Handle Input
prompt_input = st.chat_input("Ask about mule accounts, suspect channels, or UPI IDs in English/Hindi...")

# If a sidebar template was selected and not yet sent
active_query = None
if prompt_input:
    active_query = prompt_input
elif selected_template != "Select a template..." and selected_template not in [m["content"] for m in st.session_state.messages if m["role"] == "user"]:
    active_query = selected_template

if active_query:
    # Append User Message
    st.session_state.messages.append({"role": "user", "content": active_query})
    with st.chat_message("user"):
        st.markdown(active_query)

    # Generate Assistant Response
    with st.chat_message("assistant"):
        with st.spinner("Analyzing intelligence records via OpenRouter AI & Section 94 BNSS index..."):
            history_payload = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[:-1]]
            res = generate_copilot_response(active_query, history=history_payload)
            
            st.markdown(res["answer"])
            
            # Show sources
            sources = res.get("sources", [])
            if sources:
                with st.expander(f"🔍 Verified Intelligence Evidence Sources ({len(sources)} Records Retrieved)", expanded=True):
                    for s in sources:
                        c_id = s.get("case_id", "REF-ALERT")
                        cat = s.get("category", "CYBER_FRAUD")
                        risk = s.get("risk_level", "HIGH")
                        chan = s.get("channel_id", "Unknown")
                        upis = s.get("upi_ids", [])
                        raw_text = s.get("raw_text", "")[:180]
                        
                        st.markdown(f"""
                        <div class="source-card">
                            <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                                <strong style="color:#38BDF8;">[{c_id}] {chan}</strong>
                                <span style="color:#EF4444; font-weight:bold; font-size:12px;">{risk} · {cat}</span>
                            </div>
                            <div style="font-size:12px; color:#CBD5E1; margin-bottom:6px;">
                                {raw_text}...
                            </div>
                            <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
                                <span style="font-size:11px; color:#94A3B8;">UPI VPAs:</span>
                                {''.join([f'<span class="upi-pill">{u}</span>' for u in upis]) if upis else '<span style="font-size:11px; color:#64748B;">None</span>'}
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

            st.session_state.messages.append({
                "role": "assistant",
                "content": res["answer"],
                "sources": sources,
                "model_used": res.get("model_used", OPENROUTER_MODEL)
            })
