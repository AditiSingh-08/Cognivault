"""Reusable interface pieces."""
import hashlib
import html

import streamlit as st

from . import api, state

esc = lambda value: html.escape(str(value))

NAV = [("home", "Home"), ("explorer", "Explorer"), ("assistant", "Assistant")]


def html_block(markup):
    st.markdown(markup, unsafe_allow_html=True)


def header():
    online = api.check_health()
    brand, nav, status = st.columns([3, 5, 2], vertical_alignment="center")
    with brand:
        html_block('<div class="brand">◈ Cogni<em>vault</em><small>Your knowledge, connected.</small></div>')
    with nav, st.container(key="nav"):
        for col, (key, label) in zip(st.columns(3), NAV):
            col.button(label, key=f"nav_{key}", on_click=state.go, args=(key,), width="stretch",
                       type="primary" if st.session_state.section == key else "secondary")
    with status:
        cls, label = ("", "API connected") if online else ("off", "API offline")
        html_block(f'<div class="status {cls}"><i></i>{label}</div>')
        if not online:
            st.button("Recheck connection", on_click=api.check_health, args=(True,), width="stretch")
    html_block('<div class="rule"></div>')


def empty(title, text):
    html_block(f'<div class="empty"><b>{esc(title)}</b>{esc(text)}</div>')



def uploader():
    uploaded = st.file_uploader(
        "PDF file",
        type=["pdf"],
        label_visibility="collapsed"
    )

    digest = None

    if uploaded is not None:
        digest = hashlib.sha256(
            uploaded.getvalue()
        ).hexdigest()

        if digest in st.session_state.hashes:
            st.info(
                "This PDF was uploaded earlier. "
                "You can upload it again to regenerate its knowledge graph."
            )

        elif uploaded.name in st.session_state.hashes.values():
            st.warning(
                f"A file named '{uploaded.name}' was uploaded earlier. "
                "This upload will be processed again."
            )

    if st.button(
        "Upload and process",
        type="primary",
        disabled=uploaded is None
    ):
        with st.status(
            f"Processing {uploaded.name}...",
            expanded=True
        ) as status:

            st.write(
                "Uploading, extracting text and building embeddings."
            )

            data, err = api.upload_pdf(uploaded)

            status.update(
                label="Upload failed" if err else "Document ready",
                state="error" if err else "complete",
                expanded=not err
            )

        if err:
            st.error(err)

        else:
            state.add_document(digest, data)
            st.toast("PDF uploaded and processed.", icon="✅")
            st.rerun()
def stat_strip(items):
    cells = "".join(
        f'<div><b>{esc("–" if value is None else f"{value:,}" if isinstance(value, int) else value)}</b>'
        f'<span>{esc(label)}</span></div>' for label, value in items)
    html_block(f'<div class="strip">{cells}</div>')


def document_list():
    fields = [("total_pages", "pages"), ("total_characters", "characters"), ("total_chunks", "chunks"),
              ("total_vectors", "vectors"), ("total_stored", "stored records")]
    rows = ""
    for doc in reversed(st.session_state.docs):
        meta = " · ".join(f"{doc[k]:,} {label}" if isinstance(doc[k], int) else f"{doc[k]} {label}"
                          for k, label in fields if doc.get(k) is not None)
        ident = f" · ID {doc['document_id']}" if doc.get("document_id") else ""
        rows += (f'<div class="doc"><b>{esc(doc["filename"])}</b><em>● Processed</em>'
                 f'<span>{esc(meta + ident) or "No processing figures returned"}</span></div>')
    html_block(rows)


def _on_document_change():
    st.session_state.selected_document = st.session_state.document_widget


def document_selector():
    names = state.document_names()
    state.sync_selection()
    if not names:
        st.caption("No upload in this session. Questions will search what the backend already stores.")
        return
    # The widget has its own key so the choice survives switching sections.
    st.session_state.document_widget = st.session_state.selected_document
    st.selectbox("Ask questions about", names, key="document_widget", on_change=_on_document_change)


def evidence(sources, question, chat):
    if not sources:
        html_block('<div class="evidence-label">No sources were returned for this answer.</div>')
        return
    html_block(f'<div class="evidence-label">Evidence · {len(sources)} cited '
               f'page{"s" if len(sources) != 1 else ""}</div>')
    for number, src in enumerate(sources, 1):
        with st.expander(f"[{number}]  {src['filename']}  ·  page {src['page']}"):
            html_block(f'<div class="muted"><b>Document:</b> {esc(src["filename"])}<br>'
                       f'<b>Page:</b> {esc(src["page"])}<br><b>Cited for:</b> {esc(question)}</div>')
            if src.get("text"):
                st.text(src["text"])
            else:
                st.caption("The API returns the file and page only, not the passage. "
                           "Open the PDF at this page to verify the answer.")
            uses = sum(
                any((s["filename"], s["page"]) == (src["filename"], src["page"])
                    for s in m.get("sources", []))
                for m in chat["messages"])
            st.caption(f"Cited in {uses} answer{'s' if uses != 1 else ''} in this conversation.")
