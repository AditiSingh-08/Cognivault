# Cognivault frontend: Your knowledge, connected.

## 1. Analysis of the old frontend
One file (`streamlit_app.py`) holding styling, state, API calls and UI, with a sidebar plus chat layout.

Working features found: PDF upload, SHA-256 duplicate check, same-name warning, health check with 10 s cache
and recheck, document selector (defaults to latest upload), multiple chats with history, new/clear chat,
example prompts, answers with de-duplicated file and page sources, upload statistics, readable errors, retry.

## 2. New architecture
| Path | Role |
|---|---|
| `streamlit_app.py` | Entry point and routing |
| `ui/api.py` | Backend calls |
| `ui/state.py` | Session state |
| `ui/styles.py` | CSS |
| `ui/components.py` | Header, uploader, document list, evidence panels |
| `ui/graph.py` | Graph validation, layout, Plotly figure |
| `ui/views/` | `home.py`, `explorer.py`, `assistant.py` |
| `.streamlit/config.toml` | Dark theme for native widgets |

Navigation is a top bar (Home, Explorer, Assistant) instead of a sidebar.

## 3. What was reused
Reused with little change: the health check, error formatting, API call wrapper, upload and ask requests,
source cleaning, duplicate hashing and chat management. The layout and styling are new.

Behaviour changes:
- Each question shows which document it was asked about.
- The document choice survives moving between sections.
- Quick actions on Home unlock after an upload (suggested questions in the Assistant always work).

## 4. Missing backend functionality
- **Knowledge graph:** concept and relationship extraction plus a graph endpoint. The Explorer page
  shows the expected JSON. Until then it shows an empty state and an opt-in, labelled sample preview.
- **Evidence text:** `/documents/ask` returns only filename and page. If a source later includes
  `text` or `excerpt`, the evidence panel displays it automatically.
- **Document library:** there is no list endpoint, so documents and statistics cover this browser session only.
  Chats are also lost on refresh.

## 5. Back up first
Run these in the folder that holds your current `streamlit_app.py`.

    cp streamlit_app.py streamlit_app_backup.py                 # macOS / Linux
    Copy-Item streamlit_app.py streamlit_app_backup.py          # Windows PowerShell

If that folder already has `ui/` or `.streamlit/config.toml`, back those up too.
Then copy the contents of this package into the folder (include the hidden `.streamlit` folder).
To go back: `streamlit run streamlit_app_backup.py`.

## 6. Install and run
Terminal 1, your backend, as before:

    uvicorn app.main:app --reload

Terminal 2, the frontend, from the folder holding `streamlit_app.py`:

    pip install -r requirements-frontend.txt
    streamlit run streamlit_app.py

Open http://localhost:8501. Optional: set `COGNIVAULT_API_URL` if the backend is elsewhere.

## 7. Test with your backend
1. The header reads "API connected".
2. Upload a text PDF on Home: page, chunk and vector figures appear.
3. Upload the same file again: the button is disabled.
4. Ask about it in Assistant; open an evidence panel and check the page in the PDF.
5. With two PDFs, switch the selector and confirm answers cite the chosen file.
6. Start a new chat, switch back, clear it.
7. Stop the backend and ask: an error and a Retry button appear. Restart it and retry.
8. In Explorer, turn on the preview, search, filter and click a node.
