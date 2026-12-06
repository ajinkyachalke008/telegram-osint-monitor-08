"""Link Analysis & Entity Knowledge Graph Interface.

Re-exports core graph construction and visual forensics node linking capabilities.
Allows direct import from the root module:
    from link_analyzer import build_entity_graph, NODE_COLORS
"""
from dashboard.graph import (
    build_entity_graph,
    NODE_COLORS,
    calculate_centrality,
    get_cross_channel_identifiers,
    generate_seller_profile,
    plot_entity_graph,
)

__all__ = [
    "build_entity_graph",
    "NODE_COLORS",
    "calculate_centrality",
    "get_cross_channel_identifiers",
    "generate_seller_profile",
    "plot_entity_graph",
]
