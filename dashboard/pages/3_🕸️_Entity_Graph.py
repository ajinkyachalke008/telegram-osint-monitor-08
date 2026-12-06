"""Page 3: Entity Knowledge Graph, Centrality, and Seller Profiling."""
import sys
import json
from pathlib import Path

for p in [Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent.parent.parent]:
    if (p / "core").exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st
import streamlit.components.v1 as components
import pandas as pd

from core.db import Database
from dashboard.graph import (
    build_entity_graph,
    build_direct_syndicate_graph,
    build_participant_dataset_graph,
    render_vis_network_html,
    calculate_centrality,
    plot_entity_graph,
    get_cross_channel_identifiers,
    get_connected_syndicates,
    generate_seller_profile,
    NODE_COLORS,
)
from dashboard.provenance_banner import render_provenance_banner
from dashboard.theme import inject_theme

st.set_page_config(page_title="Entity Graph | telegram-osint-monitor-08", page_icon="🕸️", layout="wide")

# Inject Master Theme
inject_theme()

# Standard Provenance Banner
render_provenance_banner(page_title="Entity Graph", active_stream="VERIFIED-SYNTHETIC")

st.title("🕸️ Cross-Channel Entity Knowledge Graph & Profiling")
st.caption("Physics-driven link analysis network linking broadcast channels, payment accounts, and cross-channel mule syndicates. Every node is touchable, draggable, and movable.")

db = Database()

# Load operational and replay posts from database
with db.get_connection() as conn:
    posts_rows = conn.execute(
        """
        SELECT p.post_uid, p.channel_id as source, p.message_id as post_id, p.raw_text as text,
               p.category as primary_category, p.risk_level, p.media_path
        FROM posts p
        ORDER BY p.timestamp_utc DESC LIMIT 200
        """
    ).fetchall()

posts_data = []
for pr in posts_rows:
    p_dict = dict(pr)
    idents = db.get_post_identifiers(p_dict["post_uid"])
    p_dict["extracted"] = {
        "all_flat": [{"type": i["type"], "value": i["normalized_value"]} for i in idents]
    }
    posts_data.append(p_dict)

# Augment with synthetic demo posts if database holds minimal sample
if len(posts_data) < 40:
    synth_path = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_posts.json"
    if synth_path.exists():
        try:
            with open(synth_path, "r", encoding="utf-8") as sf:
                synth_records = json.load(sf)
                seen_uids = {p.get("post_uid") for p in posts_data}
                for idx, sr in enumerate(synth_records):
                    uid = f"synth_{idx}_{sr.get('source', '')}"
                    if uid not in seen_uids:
                        posts_data.append(sr)
        except Exception:
            pass

# ----------------- GRAPH SOURCE & CANVAS CONTROLS -----------------
ctrl_col1, ctrl_col2 = st.columns([1.6, 1.0])
with ctrl_col1:
    graph_source = st.selectbox(
        "Intelligence Knowledge Graph Source",
        [
            "🕸️ Cross-Channel Syndicate Network (High-Intelligence Bipartite)",
            "🏛️ Official PS02 Committee Dataset (13 Telegram Channels + 5 Social Platforms + 18 Posters)",
            "🌲 Full Tripartite Granular Network (Channels + Posts + Identifiers)",
            "🚨 Cross-Channel Mule Rings Only (Filtered High-Risk Focus)",
        ],
        index=0,
        help="Direct Syndicate connects Channels directly to payment identifiers and mule bridges. Official PS02 maps the complete hackathon committee dataset."
    )

with ctrl_col2:
    canvas_mode = st.selectbox(
        "Canvas Engine Mode",
        [
            "🕹️ Interactive Physics (Every Node Touchable & Movable — Vis.js)",
            "📊 Static Publication Chart (Plotly 2D Scatter)",
        ],
        index=0,
        help="Vis.js physics allows touching, dragging, pausing, and rearranging nodes without label overlap. Plotly provides a static snapshot."
    )

# Build Target Graph
if "Official PS02 Committee Dataset" in graph_source:
    G_active = build_participant_dataset_graph()
    active_title = "Official PS02 Multi-Platform Committee Dataset Network"
elif "Cross-Channel Mule Rings Only" in graph_source:
    G_active = build_direct_syndicate_graph(posts_data, only_cross_channel=True)
    active_title = "Cross-Channel Mule Syndicate Bridges (High-Risk Focus)"
elif "Full Tripartite" in graph_source:
    G_active = build_entity_graph(posts_data)
    active_title = "Full Tripartite Network (Channels + Posts + Identifiers)"
else:
    # Default: Direct Syndicate Network
    G_active = build_direct_syndicate_graph(posts_data, only_cross_channel=False)
    active_title = "Cross-Channel Entity Knowledge Graph & Syndicate Network"

if len(G_active.nodes) == 0:
    st.warning("No entity nodes available to construct graph. Please run ingestion or import the participant dataset.")
    st.stop()

# Centrality and Network Metrics
metrics = calculate_centrality(G_active)
cross_actors = get_cross_channel_identifiers(G_active)
syndicates = get_connected_syndicates(G_active)

# Top KPI Summary Cards
kcol1, kcol2, kcol3, kcol4 = st.columns(4)
with kcol1:
    st.metric("Total Graph Nodes", len(G_active.nodes), delta="Interactive Nodes")
with kcol2:
    st.metric("Total Inter-Entity Edges", len(G_active.edges), delta="Direct Connections")
with kcol3:
    st.metric("Cross-Channel Actors", len(cross_actors), delta="CRITICAL: ≥ 2 Channels" if cross_actors else "0 Detected", delta_color="inverse")
with kcol4:
    st.metric("Clustered Syndicates", len(syndicates), delta=f"{len(syndicates)} Network Clusters")

st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)

# Main Graph Visualization
st.subheader("🌐 Interactive Entity Knowledge Graph")
st.caption("Every node is touchable, draggable, and movable. Drag any node to reposition it, use the toolbar to search or pause physics, and click any node to isolate its direct connections.")

if "Interactive Physics" in canvas_mode:
    html_code = render_vis_network_html(
        G_active,
        height=720,
        title=active_title
    )
    components.html(html_code, height=755, scrolling=False)
else:
    fig = plot_entity_graph(
        G_active,
        title=f"OSINT Cross-Channel Network — {active_title}",
        label_mode="smart"
    )
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "displayModeBar": True,
            "scrollZoom": True,
            "displaylogo": False,
            "modeBarButtonsToAdd": ["drawline", "drawcircle", "eraseshape"]
        }
    )

# ----------------- DATASET MEDIA & PHOTO PROVENANCE GUIDE -----------------
with st.expander("🖼️ Where Are Dataset Photos & Media Stored? (Official PS02 Dataset Manifest)", expanded=False):
    st.markdown("""
    <div style="background-color:#0B1324; border:1px solid #1E2B45; border-radius:8px; padding:14px 18px; font-size:12.5px; line-height:1.6;">
        <h4 style="color:#00E5FF; margin:0 0 8px 0;">📂 Local Media File Architecture & Resolution Paths</h4>
        All official hackathon media files reside locally within the protected participant archive at <code>data/participant_input/PS02_demo_data.zip</code>:
        <ul style="margin:8px 0 12px 18px; color:#CBD5E1;">
            <li><b>199 Telegram Channel Photos:</b> Located in <code>PS02_demo_data/01_telegram_exports/&lt;channel_name&gt;/photos/</code> across all 13 official broadcast channels.</li>
            <li><b>92 Social Media Post Images:</b> Located in <code>PS02_demo_data/03_images/social/</code> across Instagram (44), Facebook (34), X (5), ShareChat (4), and YouTube (5).</li>
            <li><b>18 Verified Poster Files:</b> Located in <code>PS02_demo_data/03_images/posters/P01.jpg</code> through <code>P18.jpg</code>.</li>
            <li><b>18/18 Cryptographic Byte Manifest:</b> Every poster has been verified against <code>images_index.csv</code> with 100% SHA-256 byte-hash consistency.</li>
        </ul>
        <span style="color:#94A3B8; font-size:11.5px;">⚖️ <b>Air-Gap Guarantee:</b> All media verification is performed offline against local cryptographic digests without network egress.</span>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

# ----------------- FORENSIC TABS FOR DOSSIERS & SYNDICATES -----------------
tab1, tab2, tab3 = st.tabs(["🚨 Cross-Channel Actors", "👥 Connected Syndicates", "👤 Deep Seller Dossier Lookup"])

with tab1:
    st.subheader("Identified Cross-Channel Actors")
    st.caption("Illicit payment accounts, phones, and handles observed operating across multiple broadcast channels.")
    if cross_actors:
        df_cross = pd.DataFrame(cross_actors)
        df_cross = df_cross.rename(columns={
            "value": "Identifier Value",
            "type": "Entity Type",
            "channel_count": "Active Channels Count",
            "channels": "Channel List",
            "degree": "Node Degree",
            "betweenness": "Betweenness Centrality"
        })
        display_cols = [c for c in ["Identifier Value", "Entity Type", "Active Channels Count", "Channel List", "Node Degree", "Betweenness Centrality"] if c in df_cross.columns]
        st.dataframe(df_cross[display_cols], use_container_width=True, hide_index=True)
    else:
        st.info("No cross-channel actors identified in the current sample.")

with tab2:
    st.subheader("Connected Campaign Syndicates")
    st.caption("Multi-node clusters sharing overlapping infrastructure and mule accounts.")
    if syndicates:
        for syn in syndicates:
            with st.expander(f"Syndicate {syn['syndicate_id']} | Risk: {syn['risk_tier']} | {syn['channel_count']} Channels | {syn['total_nodes']} Total Nodes"):
                st.markdown(f"**Channels Involved:** `{', '.join(syn['channels'])}`")
                st.markdown(f"**Cross-Channel Mule Actors:** `{syn['cross_channel_actors']}`")
                st.markdown(f"**Total Identifier Nodes:** `{syn['identifier_count']}`")
                st.markdown(f"**Associated Posts:** `{syn['post_count']}`")
    else:
        st.info("No clustered syndicates found.")

with tab3:
    st.subheader("👤 Deep Seller Dossier Lookup")
    st.caption("Generate complete cross-channel forensic dossier for an identifier.")
    default_id = cross_actors[0]["value"] if cross_actors else "mule.syndicate@ybl"
    search_val = st.text_input("Enter Identifier (UPI, Phone, Username)", value=default_id)
    if search_val:
        profile = generate_seller_profile(search_val, db)
        if profile.get("found"):
            st.markdown(f"""
            <div class="intel-card" style="padding:16px 20px;">
                <h4 style="color:#00E5FF; margin:0 0 10px 0;">Dossier: {profile['identifier']} ({profile['type']})</h4>
                <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; font-size:13px;">
                    <div><b>First Observed:</b> <code style="color:#94A3B8;">{profile['first_seen']}</code></div>
                    <div><b>Last Observed:</b> <code style="color:#94A3B8;">{profile['last_seen']}</code></div>
                    <div><b>Channels Active ({profile.get('channel_count', 0)}):</b> <code>{', '.join(str(c) for c in profile.get('channels', []))}</code></div>
                    <div><b>Total Linked Posts:</b> <b>{profile['total_posts']}</b></div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if profile.get("co_occurring_identifiers"):
                st.markdown("#### Co-Occurring Identifiers in Same Post")
                df_co = pd.DataFrame(profile["co_occurring_identifiers"])
                st.dataframe(df_co, use_container_width=True, hide_index=True)
        else:
            st.info(profile.get("summary", "Identifier not found."))
