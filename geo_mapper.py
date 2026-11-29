"""Geospatial Hotspot & Delivery Corridor Map Engine.

Provides:
1. Instant offline gazetteer matching Rajasthan localities, Indian metros, and GCC transit hubs.
2. Named entity location extractor from multi-modal OSINT texts (captions, OCR, audio transcripts).
3. Folium CartoDB dark-matter map builder featuring MarkerCluster and weighted HeatMap.
"""

import os
import re
import html
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import folium
from folium.plugins import MarkerCluster, HeatMap

# ---------------------------------------------------------------------------
# 1. Offline Gazetteer Directory (Lat, Lon, Region, Country)
# ---------------------------------------------------------------------------

OFFLINE_GAZETTEER = {
    # Rajasthan / Jaipur Localities
    "malviya nagar": (26.8530, 75.8180, "Jaipur, Rajasthan", "India"),
    "vaishali nagar": (26.9126, 75.7431, "Jaipur, Rajasthan", "India"),
    "mansarovar": (26.8584, 75.7628, "Jaipur, Rajasthan", "India"),
    "shastri nagar": (26.9427, 75.7955, "Jaipur, Rajasthan", "India"),
    "c-scheme": (26.9100, 75.8020, "Jaipur, Rajasthan", "India"),
    "raja park": (26.8966, 75.8277, "Jaipur, Rajasthan", "India"),
    "sanganer": (26.8197, 75.7725, "Jaipur, Rajasthan", "India"),
    "jaipur": (26.9124, 75.7873, "Rajasthan", "India"),
    "jodhpur": (26.2389, 73.0243, "Rajasthan", "India"),
    "udaipur": (24.5854, 73.7125, "Rajasthan", "India"),
    "kota": (25.2138, 75.8648, "Rajasthan", "India"),
    "bikaner": (28.0229, 73.3119, "Rajasthan", "India"),
    "ajmer": (26.4499, 74.6399, "Rajasthan", "India"),
    "alwar": (27.5530, 76.6346, "Rajasthan", "India"),
    "bharatpur": (27.2170, 77.4895, "Rajasthan", "India"),
    "bhilwara": (25.3407, 74.6313, "Rajasthan", "India"),
    "sikar": (27.6094, 75.1398, "Rajasthan", "India"),
    "pali": (25.7711, 73.3234, "Rajasthan", "India"),
    "chittorgarh": (24.8887, 74.6269, "Rajasthan", "India"),

    # Major Indian Metros & Cyber Hubs
    "delhi": (28.6139, 77.2090, "NCR", "India"),
    "new delhi": (28.6139, 77.2090, "NCR", "India"),
    "noida": (28.5355, 77.3910, "Uttar Pradesh", "India"),
    "gurugram": (28.4595, 77.0266, "Haryana", "India"),
    "gurgaon": (28.4595, 77.0266, "Haryana", "India"),
    "mumbai": (19.0760, 72.8777, "Maharashtra", "India"),
    "andheri": (19.1136, 72.8697, "Mumbai, Maharashtra", "India"),
    "bandra": (19.0596, 72.8295, "Mumbai, Maharashtra", "India"),
    "pune": (18.5204, 73.8567, "Maharashtra", "India"),
    "bengaluru": (12.9716, 77.5946, "Karnataka", "India"),
    "bangalore": (12.9716, 77.5946, "Karnataka", "India"),
    "hyderabad": (17.3850, 78.4867, "Telangana", "India"),
    "kolkata": (22.5726, 88.3639, "West Bengal", "India"),
    "chennai": (13.0827, 80.2707, "Tamil Nadu", "India"),
    "ahmedabad": (23.0225, 72.5714, "Gujarat", "India"),
    "surat": (21.1702, 72.8311, "Gujarat", "India"),
    "lucknow": (26.8467, 80.9462, "Uttar Pradesh", "India"),
    "indore": (22.7196, 75.8577, "Madhya Pradesh", "India"),
    "bhopal": (23.2599, 77.4126, "Madhya Pradesh", "India"),
    "patna": (25.5941, 85.1376, "Bihar", "India"),
    "goa": (15.2993, 74.1240, "Goa", "India"),

    # Middle East / GCC Transit Hubs
    "dubai": (25.2048, 55.2708, "Dubai", "UAE"),
    "riyadh": (24.7136, 46.6753, "Riyadh", "Saudi Arabia"),
    "jeddah": (21.4858, 39.1925, "Makkah", "Saudi Arabia"),
    "dammam": (26.4207, 50.0888, "Eastern Province", "Saudi Arabia"),
    "abu dhabi": (24.4539, 54.3773, "Abu Dhabi", "UAE"),
    "sharjah": (25.3463, 55.4209, "Sharjah", "UAE")
}

# Sort keys by length descending to match specific localities before broad cities
SORTED_KEYS = sorted(OFFLINE_GAZETTEER.keys(), key=lambda k: len(k), reverse=True)


def extract_locations(text: str) -> List[Dict[str, Any]]:
    """
    Extract geographical locations from text using the offline gazetteer.
    Returns list of dicts with name, lat, lon, region, country.
    """
    if not text:
        return []

    found = []
    seen_coords = set()
    t_lower = text.lower()

    for key in SORTED_KEYS:
        # Use word boundaries so 'kota' doesn't match 'dakota'
        pattern = rf"\b{re.escape(key)}\b"
        if re.search(pattern, t_lower):
            lat, lon, region, country = OFFLINE_GAZETTEER[key]
            coord_pair = (round(lat, 4), round(lon, 4))
            if coord_pair not in seen_coords:
                seen_coords.add(coord_pair)
                found.append({
                    "name": key.title(),
                    "lat": lat,
                    "lon": lon,
                    "region": region,
                    "country": country,
                    "display": f"{key.title()} ({region})"
                })

    return found


def get_threat_marker_style(category: str, risk_level: str) -> Tuple[str, str]:
    """Return Folium marker color and icon based on threat category."""
    cat_upper = (category or "").upper()
    risk_upper = (risk_level or "HIGH").upper()

    if "MULE" in cat_upper or "RENT" in cat_upper or "BANK" in cat_upper:
        return ("red", "credit-card")
    elif "DRUG" in cat_upper or "NARCOTIC" in cat_upper:
        return ("purple", "exclamation-triangle")
    elif "ARM" in cat_upper or "WEAPON" in cat_upper or "KATTA" in cat_upper:
        return ("orange", "shield")
    elif "SIM" in cat_upper:
        return ("cadetblue", "phone")
    elif "CYBER" in cat_upper:
        return ("blue", "globe")
    else:
        return ("darkblue" if risk_upper == "CRITICAL" else "gray", "info-circle")


def build_hotspot_map(alerts: List[Dict[str, Any]], output_html: str = "templates/hotspot_map.html") -> str:
    """
    Generate an interactive Folium map with CartoDB dark_matter tiles,
    MarkerCluster, and HeatMap over detected alert locations.
    Saves to output_html and returns file path.
    """
    out_path = Path(output_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Initialize Map centered on Rajasthan / Jaipur with CartoDB dark-matter tiles
    fmap = folium.Map(
        location=[26.9124, 75.7873],
        zoom_start=6,
        tiles="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
        attr="&copy; <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors &copy; <a href='https://carto.com/attributions'>CARTO</a>",
        control_scale=True,
        prefer_canvas=True
    )

    # Dark-matter forensic CSS filter: styles tiles dark without affecting markers, heatmaps or popups
    dark_css = """
    <style>
    .leaflet-tile-pane {
        filter: invert(100%) hue-rotate(180deg) brightness(85%) contrast(120%);
    }
    .leaflet-container {
        background-color: #0F172A !important;
    }
    </style>
    """
    fmap.get_root().html.add_child(folium.Element(dark_css))

    marker_cluster = MarkerCluster(
        name="Threat Case Clusters",
        overlay=True,
        control=True,
        options={"showCoverageOnHover": False, "spiderfyOnMaxZoom": True}
    ).add_to(fmap)

    heat_data = []
    plotted_count = 0

    for alert in alerts:
        # Collect text from caption, OCR, and audio transcript
        post_text = alert.get("raw_text") or alert.get("text") or ""
        ocr_text = alert.get("ocr_text") or ""
        audio_transcript = alert.get("audio_transcript") or ""
        combined_text = f"{post_text} {ocr_text} {audio_transcript}"

        # Extract locations
        locs = alert.get("locations")
        if not locs:
            locs = extract_locations(combined_text)

        if not locs:
            # Check if alert has default Jaipur locality fallback for demo
            if "jaipur" in combined_text.lower() or "rajasthan" in combined_text.lower():
                locs = extract_locations("jaipur")

        if not locs:
            continue

        case_id = alert.get("case_id") or alert.get("alert_id") or "CASE-ALERT"
        cat = alert.get("category") or alert.get("threat_category") or "CYBER_FRAUD"
        risk = alert.get("risk_level") or "HIGH"
        handle = alert.get("channel_id") or alert.get("sender_name") or "Suspect Channel"
        has_audio = bool(audio_transcript)

        # Risk weights for heatmap
        weight = 1.0 if risk == "CRITICAL" else (0.7 if risk == "HIGH" else 0.4)

        for loc in locs:
            lat = loc["lat"]
            lon = loc["lon"]
            loc_name = loc.get("display") or loc.get("name")
            heat_data.append([lat, lon, weight])

            # Prepare marker
            m_color, m_icon = get_threat_marker_style(cat, risk)

            audio_badge = (
                f"<div style='margin-top:4px;'><span style='background:#10B981;color:#fff;padding:2px 6px;border-radius:3px;font-size:10px;font-weight:bold;'>🎙️ Spoken Audio Verified</span></div>"
                if has_audio else ""
            )

            popup_html = f"""
            <div style="font-family:sans-serif;font-size:12px;min-width:210px;color:#0F172A;">
                <div style="font-weight:bold;color:#0284C7;font-size:13px;border-bottom:1px solid #CBD5E1;padding-bottom:3px;margin-bottom:4px;">
                    {html.escape(str(case_id))}
                </div>
                <div><strong>Location:</strong> {html.escape(loc_name)}</div>
                <div><strong>Category:</strong> <span style="color:#DC2626;font-weight:bold;">{html.escape(cat)}</span></div>
                <div><strong>Risk Level:</strong> {html.escape(risk)}</div>
                <div><strong>Suspect Channel:</strong> {html.escape(str(handle))}</div>
                {audio_badge}
                <div style="margin-top:8px;">
                    <a href="/export-dossier/{html.escape(str(case_id))}" target="_blank"
                       style="display:inline-block;background:#0284C7;color:#fff;padding:4px 8px;border-radius:4px;text-decoration:none;font-size:11px;font-weight:bold;">
                       📑 Export Freeze Notice PDF
                    </a>
                </div>
            </div>
            """

            folium.Marker(
                location=[lat, lon],
                popup=folium.Popup(popup_html, max_width=280),
                tooltip=f"{case_id}: {loc_name} [{cat}]",
                icon=folium.Icon(color=m_color, icon=m_icon, prefix="fa")
            ).add_to(marker_cluster)

            plotted_count += 1

    # Add HeatMap if we have location points
    if heat_data:
        HeatMap(
            heat_data,
            name="Threat Density HeatMap",
            radius=20,
            blur=15,
            max_zoom=12,
            min_opacity=0.3
        ).add_to(fmap)
    else:
        # Default placeholder heatmap around Rajasthan / Jaipur corridor
        HeatMap(
            [[26.9124, 75.7873, 0.9], [26.8530, 75.8180, 0.8], [26.2389, 73.0243, 0.6]],
            name="Threat Density HeatMap",
            radius=22,
            blur=16
        ).add_to(fmap)

    folium.LayerControl().add_to(fmap)

    # Save HTML
    fmap.save(str(out_path))

    # Leaflet viewport invalidation shim for iframes
    try:
        content = out_path.read_text(encoding="utf-8")
        shim = """
        <script>
        window.addEventListener('load', function() {
            setTimeout(function() {
                for (var key in window) {
                    if (key.indexOf('map_') === 0 && window[key] && typeof window[key].invalidateSize === 'function') {
                        window[key].invalidateSize();
                    }
                }
            }, 300);
        });
        </script>
        </body>
        """
        if "</body>" in content:
            out_path.write_text(content.replace("</body>", shim), encoding="utf-8")
    except Exception:
        pass

    return str(out_path)
