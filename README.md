# Cognivault | AI-Powered Document Intelligence

### Ask questions. Retrieve context. Get grounded answers.

Cognivault is a Retrieval-Augmented Generation (RAG) application that enables users to upload PDF documents and ask questions about their content using natural language.

It combines **semantic search, BM25-based keyword retrieval, vector databases, and Google Gemini** to retrieve relevant document passages and generate context-grounded answers.

The project focuses on building a modular AI application with improved retrieval quality, document processing, and reliable answer generation.

**Tech Stack:** Python · FastAPI · LangChain · Hugging Face · ChromaDB · BM25 · Google Gemini · Streamlit

**Repository:** [GitHub – Cognivault](https://github.com/AditiSingh-08/Cognivault)

---

## Project Highlights

- Built an end-to-end RAG pipeline for PDF-based question answering.
- Implemented document extraction, cleaning, chunking, and metadata preservation using PyMuPDF.
- Integrated Hugging Face embeddings using `all-MiniLM-L6-v2`.
- Implemented hybrid retrieval combining semantic search and BM25 keyword search.
- Applied Reciprocal Rank Fusion (RRF) to combine retrieval rankings.
- Developed a section-aware ranking heuristic for stage-oriented questions.
- Integrated Google Gemini for context-grounded answer generation.
- Built REST APIs using FastAPI and a user interface using Streamlit.
- Added PDF validation and duplicate-filename upload handling.

---

## Why Cognivault?

Finding specific information in lengthy PDF documents can be time-consuming.

Traditional keyword searches may miss relevant information when users phrase questions differently from the document. General-purpose LLMs may also generate answers that are not supported by a particular document.

Cognivault addresses these challenges through Retrieval-Augmented Generation.

Instead of relying only on an LLM's existing knowledge, it retrieves relevant information from uploaded documents and uses that context to generate answers.

---

## System Architecture

### Document Ingestion Pipeline

```text
PDF Upload
    |
    v
PDF Validation
    |
    v
Text Extraction (PyMuPDF)
    |
    v
Text Cleaning
    |
    v
Text Chunking
    |
    v
Metadata Assignment
    |
    v
Embedding Generation
    |
    v
ChromaDB Vector Storage
```

### Question Answering Pipeline

```text
User Question
      |
      v
Query Embedding
      |
      v
Hybrid Retrieval
   /        \
  v          v
Semantic    BM25
 Search    Search
  \          /
   v        v
 Reciprocal Rank
     Fusion
      |
      v
Relevant Context
      |
      v
 Google Gemini
      |
      v
Grounded Answer
```

---

## Engineering Highlights

### 1. Hybrid Retrieval

Semantic search is useful for understanding the meaning of a question, but it may not always retrieve every relevant section required for a complete answer.

To improve retrieval coverage, Cognivault combines:

- **Semantic Search:** Retrieves content using vector similarity.
- **BM25:** Retrieves content using keyword relevance.
- **Reciprocal Rank Fusion:** Combines the rankings from both retrieval methods.

### 2. Section-Aware Retrieval

Implemented a heading-based ranking heuristic for questions involving stages, steps, phases, and workflows.

For relevant questions, chunks containing recognized section headings receive an additional ranking preference.

This was tested using a document containing a six-stage service desk incident priority triage pipeline.

### 3. Document Consistency

Identified an issue where uploading a PDF with an existing filename could leave previously stored chunks in ChromaDB.

Updated the upload workflow to remove previously stored chunks matching the same filename before storing the replacement document.

### 4. Context-Grounded Generation

Integrated Google Gemini through LangChain.

Improved prompt instructions to encourage the model to:

- Use retrieved document context.
- Preserve the order of workflow stages.
- Retain original technical terminology.
- Acknowledge when sufficient information is unavailable.

---

## Technology Stack

| Technology | Application |
|---|---|
| Python | Core development |
| FastAPI | Backend REST APIs |
| Uvicorn | ASGI server |
| Streamlit | Frontend interface |
| PyMuPDF | PDF text extraction |
| LangChain | LLM and embedding integrations |
| Hugging Face | Embedding generation |
| all-MiniLM-L6-v2 | Sentence embedding model |
| ChromaDB | Vector storage and semantic retrieval |
| rank_bm25 | Keyword-based retrieval |
| Google Gemini | LLM-based answer generation |
| Git & GitHub | Version control |

---

## How It Works

1. **Upload:** The user uploads a PDF through the application.
2. **Extract:** PyMuPDF extracts text from individual pages.
3. **Clean and Chunk:** Extracted text is cleaned and divided into overlapping chunks.
4. **Embed:** Hugging Face converts document chunks into 384-dimensional vectors.
5. **Store:** Chunks, embeddings, and metadata are stored in ChromaDB.
6. **Retrieve:** Semantic search and BM25 identify relevant passages, with rankings combined through RRF.
7. **Generate:** Retrieved context is passed to Google Gemini to generate a grounded response.

### Chunking Configuration

| Parameter | Value |
|---|---|
| Chunk size | 500 characters |
| Chunk overlap | 50 characters |
| Embedding model | all-MiniLM-L6-v2 |
| Vector dimensions | 384 |

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Welcome endpoint |
| GET | `/health` | Health check |
| POST | `/documents/upload` | Upload and process PDF |
| POST | `/documents/ask` | Ask questions about documents |

Interactive API documentation:

`http://127.0.0.1:8000/docs`

Available when the FastAPI server is running locally.

---

## Project Structure

```text
Cognivault/
│
├── app/
│   ├── api/
│   │   ├── document_routes.py
│   │   └── query_routes.py
│   │
│   ├── core/
│   │
│   ├── services/
│   │   ├── document_loader.py
│   │   ├── embedding_service.py
│   │   ├── vector_store.py
│   │   └── llm_service.py
│   │
│   ├── __init__.py
│   └── main.py
│
├── frontend/
│   └── streamlit_app.py
│
├── data/
│   └── uploads/
│
├── tests/
│
├── docs/
│   ├── architecture.md
│   └── development-log.md
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Installation and Setup

### Prerequisites

- Python 3.12
- Google Gemini API key
- Git

### 1. Clone the repository

```bash
git clone https://github.com/AditiSingh-08/Cognivault.git
cd Cognivault
```

### 2. Create a virtual environment

```bash
py -3.12 -m venv venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

```env
GOOGLE_API_KEY=your_api_key
GEMINI_MODEL=your_model_name
```

Keep your API key private. Never commit `.env` to GitHub.

---

## Running the Application

### Start the backend

```bash
python -m uvicorn app.main:app --reload
```

Backend URL:

`http://127.0.0.1:8000`

### Start the frontend

Open another terminal, activate the virtual environment, and run:

```bash
streamlit run frontend/streamlit_app.py
```

---

## Development Status

Cognivault is an actively developing project.

### Implemented

- [x] PDF text extraction and cleaning
- [x] Recursive text chunking
- [x] Page-level and chunk-level metadata
- [x] Hugging Face embedding integration
- [x] Persistent ChromaDB storage
- [x] Semantic retrieval
- [x] BM25 keyword retrieval
- [x] Hybrid retrieval using RRF
- [x] Section-aware retrieval heuristic
- [x] Google Gemini integration
- [x] Context-grounded answer generation
- [x] FastAPI backend
- [x] PDF upload validation
- [x] Duplicate-filename upload handling
- [x] Streamlit frontend

### Upcoming Improvements

- [ ] Systematic retrieval evaluation (Hit Rate, MRR)
- [ ] Retrieval reranking
- [ ] OCR support for scanned PDFs
- [ ] Improved multi-document retrieval
- [ ] Expanded automated testing
- [ ] Docker integration
- [ ] Cloud deployment
- [ ] Authentication and access control
- [ ] Logging and monitoring

---

## Future Direction

The goal is to evolve Cognivault into a more robust document intelligence application through better retrieval evaluation, reranking, scanned-document support, multi-document workflows, and deployment.

---

## About the Developer

**Aditi Singh**

B.Tech – Computer Science and Engineering (AI & ML)

- GitHub: [AditiSingh-08](https://github.com/AditiSingh-08)
- Project: [Cognivault](https://github.com/AditiSingh-08/Cognivault)

---

*Building Cognivault to explore RAG, document intelligence, hybrid retrieval, vector databases, and practical GenAI application development.*
