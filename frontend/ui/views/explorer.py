
"""Knowledge Explorer."""

import streamlit as st

from .. import api, graph
from .. import components as ui
from .. import state


def _pick_from_chart():
    event = st.session_state.get("graph_chart") or {}

    for point in (event.get("selection") or {}).get("points", []):
        node_id = point.get("customdata")
        node_id = node_id[0] if isinstance(node_id, list) else node_id

        if node_id:
            st.session_state.graph_node = node_id


def _pick_from_list():
    st.session_state.graph_node = st.session_state.graph_node_widget


def _details(data, node_id):
    if node_id not in data["nodes"]:
        ui.empty("Select a concept", "Click a node or choose it from the list.")
        return

    node = data["nodes"][node_id]

    st.markdown(f"#### {ui.esc(node['label'])}")
    st.caption("Central concept" if node["kind"] == "central" else "Related concept")

    if node["description"]:
        st.text(node["description"])

    st.markdown("**Connections**")

    links = graph.neighbours(data, node_id)

    ui.html_block(
        "".join(
            f'<div class="muted">{arrow} {ui.esc(rel)} '
            f'<b>{ui.esc(data["nodes"][other]["label"])}</b></div>'
            for other, rel, arrow in links
        )
        or '<div class="muted">No connections.</div>'
    )

    st.markdown("**References**")

    ui.html_block(
        "".join(
            f'<div class="muted">📄 {ui.esc(ref["filename"])} '
            f'· page {ui.esc(ref.get("page", "?"))}</div>'
            for ref in node["refs"]
        )
        or '<div class="muted">No page reference.</div>'
    )

    st.button(
        "Ask about this concept →",
        type="primary",
        on_click=state.ask_from_anywhere,
        args=(f"Explain '{node['label']}' as described in the document.",)
    )


def _retry(document_id):
    _, error = api.retry_graph(document_id)
    st.session_state.retry_error = error


def _status_banner(raw, document_id):
    """Say how far extraction got. True if there is a graph to show."""
    status = raw["status"]

    if status == "completed":
        st.success("Complete knowledge graph.")
        return True

    if status == "processing":
        st.info("Knowledge graph is still processing.")
        st.button("Refresh status")
    elif status == "incomplete":
        st.warning(
            f"Incomplete knowledge graph: {raw['missing_chunks']} of "
            f"{raw['total_chunks']} chunks are missing. Concepts and "
            "connections may be absent."
        )
    elif status == "failed":
        st.error("Knowledge extraction did not finish.")
    else:
        st.warning("The backend did not report whether this graph is complete.")

    if raw.get("retry_available", False):
        st.button(
            "Retry missing chunks",
            on_click=_retry,
            args=(document_id,)
        )

    error = st.session_state.pop("retry_error", None)
    if error:
        st.error(error)

    return bool(raw["concepts"])


def render():
    st.markdown("## Knowledge Explorer")

    ui.html_block(
        '<div class="muted">See how the ideas in your documents relate.</div>'
    )

    documents = [
        doc for doc in st.session_state.get("docs", [])
        if doc.get("document_id")
    ]

    if not documents:
        ui.empty(
            "Your knowledge graph is waiting",
            "Upload a PDF to begin exploring its concepts."
        )
        return

    # Use document ID as the unique identity, not filename.
    selected_id = st.selectbox(
        "Choose document",
        options=[doc["document_id"] for doc in documents],
        index=len(documents) - 1,
        format_func=lambda doc_id: next(
            f"{doc['filename']} · {doc_id[:8]}"
            for doc in documents
            if doc["document_id"] == doc_id
        ),
        key="explorer_document_id"
    )

    raw, error = api.fetch_graph(selected_id)

    if error:
        st.info("Knowledge graph is unavailable.")
        with st.expander("Technical details"):
            st.code(error)
        return

    if not _status_banner(raw, selected_id):
        return

    data = graph.normalise(raw)

    if not data["nodes"]:
        ui.empty("No concepts found", "No usable concepts were returned.")
        return

    nodes = data["nodes"]

    f1, f2, f3 = st.columns(3)

    query = f1.text_input(
        "Search concepts",
        placeholder="Type part of a name"
    ).strip().lower()

    kind = f2.selectbox(
        "Show",
        ["All concepts", "Central only", "Related only"]
    )

    files = sorted({
        ref["filename"]
        for node in nodes.values()
        for ref in node["refs"]
        if ref.get("filename")
    })

    source = f3.selectbox(
        "Referenced in",
        ["Any document", *files]
    )

    matches = None

    if query or kind != "All concepts" or source != "Any document":
        matches = {
            node_id
            for node_id, node in nodes.items()
            if query in node["label"].lower()
            and (
                kind == "All concepts"
                or kind.lower().startswith(node["kind"])
            )
            and (
                source == "Any document"
                or any(ref["filename"] == source for ref in node["refs"])
            )
        }

        if not matches:
            st.info("No concept matches these filters.")

    if st.session_state.graph_node not in nodes:
        st.session_state.graph_node = None

    canvas, panel = st.columns([8, 4], gap="medium")

    with canvas:
        st.plotly_chart(
            graph.figure(data, st.session_state.graph_node, matches),
            key="graph_chart",
            on_select=_pick_from_chart,
            selection_mode="points",
            config={"displayModeBar": False}
        )

        st.caption("● Large violet: central · ● Small blue: related")

    with panel, st.container(key="panel_node"):
        options = [
            node_id for node_id in nodes
            if matches is None or node_id in matches
        ]

        current = st.session_state.graph_node

        if current and current not in options:
            current = None
            st.session_state.graph_node = None

        if options:
            st.selectbox(
                "Inspect",
                options,
                index=options.index(current) if current in options else None,
                format_func=lambda node_id: nodes[node_id]["label"],
                key="graph_node_widget",
                on_change=_pick_from_list,
                placeholder="Choose a concept"
            )

            _details(data, st.session_state.graph_node)
        else:
            ui.empty("No concepts found", "Try changing the filters.")
