
"""Knowledge graph: validation, layout and Plotly rendering."""

import math
import plotly.graph_objects as go

MAX_NODES = 30

SAMPLE = {
    "nodes": [
        {"id": "ml", "label": "Machine learning", "kind": "central",
         "description": "Sample central concept.",
         "refs": [{"filename": "sample-handbook.pdf", "page": 3}]},
        {"id": "data", "label": "Data quality", "kind": "central",
         "description": "Sample central concept.",
         "refs": [{"filename": "sample-handbook.pdf", "page": 11}]},
        {"id": "sup", "label": "Supervised learning", "kind": "related", "refs": []},
        {"id": "eval", "label": "Evaluation", "kind": "related", "refs": []},
        {"id": "over", "label": "Overfitting", "kind": "related", "refs": []},
        {"id": "label", "label": "Labelling", "kind": "related", "refs": []},
        {"id": "bias", "label": "Sampling bias", "kind": "related", "refs": []},
        {"id": "clean", "label": "Cleaning", "kind": "related", "refs": []},
    ],
    "edges": [
        {"source": "ml", "target": "sup", "relation": "includes"},
        {"source": "ml", "target": "eval", "relation": "measured by"},
        {"source": "ml", "target": "over", "relation": "at risk of"},
        {"source": "ml", "target": "data", "relation": "depends on"},
        {"source": "sup", "target": "label", "relation": "requires"},
        {"source": "data", "target": "label", "relation": "affected by"},
        {"source": "data", "target": "bias", "relation": "weakened by"},
        {"source": "data", "target": "clean", "relation": "improved by"},
    ],
}


def normalise(raw):
    """Convert backend concepts/relationships or graph nodes/edges."""

    raw = raw if isinstance(raw, dict) else {}

    # Convert the actual backend response into frontend graph format.
    if "concepts" in raw:
        converted_nodes = []

        for concept in raw.get("concepts", []):
            if not isinstance(concept, dict):
                continue

            converted_nodes.append({
                "id": concept.get("id"),
                "label": concept.get("name"),
                "description": concept.get("description", ""),
                "kind": "related",
                "refs": [
                    {
                        "filename": ref.get("source", "Unknown"),
                        "page": ref.get("page", "?")
                    }
                    for ref in concept.get("references", [])
                    if isinstance(ref, dict)
                ]
            })

        raw = {
            "nodes": converted_nodes,
            "edges": raw.get("relationships", [])
        }

    nodes = {}

    for n in raw.get("nodes") or []:
        if not isinstance(n, dict):
            continue

        if n.get("id") is None or not n.get("label"):
            continue

        refs = [
            r for r in n.get("refs") or []
            if isinstance(r, dict) and r.get("filename")
        ]

        nodes[str(n["id"])] = {
            "id": str(n["id"]),
            "label": str(n["label"]),
            "kind": "central" if n.get("kind") == "central" else "related",
            "description": str(n.get("description") or ""),
            "refs": refs
        }

    # Prefer concepts with the most connections as central nodes.
    degree = {node_id: 0 for node_id in nodes}

    for edge in raw.get("edges") or []:
        if not isinstance(edge, dict):
            continue

        source = str(edge.get("source", ""))
        target = str(edge.get("target", ""))

        if source in degree and target in degree:
            degree[source] += 1
            degree[target] += 1

    if nodes and not any(n["kind"] == "central" for n in nodes.values()):
        central_id = max(degree, key=degree.get)
        nodes[central_id]["kind"] = "central"

    ordered = sorted(
        nodes.values(),
        key=lambda n: (
            n["kind"] != "central",
            -degree[n["id"]]
        )
    )[:MAX_NODES]

    nodes = {n["id"]: n for n in ordered}

    edges = []

    for e in raw.get("edges") or []:
        if not isinstance(e, dict):
            continue

        source = str(e.get("source", ""))
        target = str(e.get("target", ""))

        if source in nodes and target in nodes:
            edges.append({
                "source": source,
                "target": target,
                "relation": str(
                    e.get("relation")
                    or e.get("relationship")
                    or "related to"
                )
            })

    return {"nodes": nodes, "edges": edges}


def neighbours(graph, node_id):
    found = []

    for edge in graph["edges"]:
        if edge["source"] == node_id:
            found.append((
                edge["target"],
                edge["relation"],
                "→"
            ))

        elif edge["target"] == node_id:
            found.append((
                edge["source"],
                edge["relation"],
                "←"
            ))

    return found


def layout(graph):
    """Deterministic radial layout."""

    nodes = graph["nodes"]

    centres = [
        i for i, n in nodes.items()
        if n["kind"] == "central"
    ]

    others = [
        i for i in nodes
        if i not in centres
    ]

    pos = {}

    radius = 0 if len(centres) == 1 else 0.42

    for k, node_id in enumerate(centres):
        angle = math.pi + 2 * math.pi * k / len(centres)

        pos[node_id] = (
            radius * math.cos(angle),
            radius * math.sin(angle)
        )

    def parent_angle(node_id):
        for other, _, _ in neighbours(graph, node_id):
            if other in pos:
                x, y = pos[other]
                return math.atan2(y, x) % (2 * math.pi)

        return 0.0

    for k, node_id in enumerate(sorted(others, key=parent_angle)):
        angle = 2 * math.pi * (k + 0.5) / max(len(others), 1)

        pos[node_id] = (
            math.cos(angle),
            math.sin(angle)
        )

    return pos


def figure(graph, selected=None, matches=None):
    """Render the knowledge graph using Plotly."""

    pos = layout(graph)
    nodes = graph["nodes"]

    near = (
        {selected}
        | {n for n, _, _ in neighbours(graph, selected)}
        if selected in nodes else None
    )

    fig = go.Figure()

    for edge in graph["edges"]:
        hot = selected in (
            edge["source"],
            edge["target"]
        )

        x0, y0 = pos[edge["source"]]
        x1, y1 = pos[edge["target"]]

        fig.add_scatter(
            x=[x0, x1],
            y=[y0, y1],
            mode="lines",
            hoverinfo="skip",
            line=dict(
                width=2.4 if hot else 1,
                color=(
                    "#4DA3FF" if hot
                    else "rgba(148,163,220,.10)" if near
                    else "rgba(148,163,220,.28)"
                )
            )
        )

    ids = list(nodes)

    def lit(node_id):
        return (
            (near is None or node_id in near)
            and (matches is None or node_id in matches)
        )

    colours = {
        "central": "#8B7CF6",
        "related": "#4DA3FF"
    }

    fig.add_scatter(
        x=[pos[i][0] for i in ids],
        y=[pos[i][1] for i in ids],
        mode="markers+text",
        customdata=ids,
        text=[nodes[i]["label"] for i in ids],
        textposition="bottom center",
        textfont=dict(
            size=12,
            color=[
                "#E8EBF4" if lit(i) else "#515A74"
                for i in ids
            ]
        ),
        hovertext=[
            f"{nodes[i]['label']} · {len(neighbours(graph, i))} links"
            for i in ids
        ],
        hoverinfo="text",
        marker=dict(
            size=[
                34 if nodes[i]["kind"] == "central" else 18
                for i in ids
            ],
            color=[
                colours[nodes[i]["kind"]]
                for i in ids
            ],
            opacity=[
                1 if lit(i) else .2
                for i in ids
            ],
            line=dict(
                width=[
                    3 if i == selected else 1
                    for i in ids
                ],
                color=[
                    "#FFFFFF" if i == selected else "#0A0E1A"
                    for i in ids
                ]
            )
        )
    )

    fig.update_layout(
        height=480,
        showlegend=False,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        clickmode="event+select",
        dragmode=False,
        xaxis=dict(
            visible=False,
            range=[-1.4, 1.4],
            fixedrange=True
        ),
        yaxis=dict(
            visible=False,
            range=[-1.3, 1.2],
            fixedrange=True
        )
    )

    return fig
