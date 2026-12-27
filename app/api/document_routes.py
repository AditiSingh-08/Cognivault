
import os
import re
import uuid
import json
import threading
import pymupdf

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    BackgroundTasks
)

from app.services.document_loader import (
    extract_text_from_pdf,
    split_text_into_chunks
)

from app.services.embedding_service import (
    load_embedding_model,
    generate_embeddings
)

from app.services.vector_store import (
    create_vector_store,
    store_embeddings
)

from app.services.knowledge_extractor import (
    extract_knowledge_from_chunks,
    save_knowledge_graph,
    load_graph
)


router = APIRouter()

# Folder where uploaded PDFs will be stored.
UPLOAD_DIR = "data/uploads"

os.makedirs(UPLOAD_DIR, exist_ok=True)

# Chunks are kept so that a retry does not need the PDF again.
CHUNKS_DIR = "data/chunks"

# Extractions running in this server process.
running_jobs = set()
running_lock = threading.Lock()


def chunks_path(document_id):
    return os.path.join(CHUNKS_DIR, f"{document_id}.json")


def save_chunks(document_id, chunks):
    os.makedirs(CHUNKS_DIR, exist_ok=True)

    with open(chunks_path(document_id), "w", encoding="utf-8") as file:
        json.dump(
            [
                {"text": c["text"], "metadata": c["metadata"]}
                for c in chunks
            ],
            file,
            ensure_ascii=False
        )


def start_job(document_id):
    """Mark a document as processing. False if it already is."""
    with running_lock:
        if document_id in running_jobs:
            return False

        running_jobs.add(document_id)
        return True


def process_knowledge_graph(document_id, chunks):
    """
    Extract concepts and relationships from document chunks
    and save the resulting knowledge graph.
    """

    try:
        print(
            f"Starting knowledge extraction for: {document_id}"
        )

        knowledge = extract_knowledge_from_chunks(chunks)

        save_knowledge_graph(document_id, knowledge)

        missing = getattr(knowledge, "missing_chunks", 0)

        print(
            f"Knowledge extraction incomplete: {missing} chunk(s) missing."
            if missing
            else "Knowledge extraction completed successfully."
        )

        print(
            f"Total concepts: {len(knowledge['concepts'])}"
        )

        print(
            f"Total relationships: "
            f"{len(knowledge['relationships'])}"
        )

    except Exception as error:
        print(
            f"Knowledge extraction failed: {error}"
        )

    finally:
        with running_lock:
            running_jobs.discard(document_id)


@router.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):

    # Step 1: Validate file extension.
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    # Step 2: Create safe filename and unique document ID.
    filename = os.path.basename(file.filename)
    document_id = uuid.uuid4().hex

    file_path = os.path.join(
        UPLOAD_DIR,
        filename
    )

    # Step 3: Read uploaded PDF.
    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded PDF is empty"
        )

    # Step 4: Validate actual PDF content.
    try:
        with pymupdf.open(
            stream=content,
            filetype="pdf"
        ) as pdf:

            if pdf.page_count == 0:
                raise HTTPException(
                    status_code=422,
                    detail="PDF contains no pages"
                )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=422,
            detail="Invalid or corrupted PDF file"
        )

    # Step 5: Save PDF.
    with open(file_path, "wb") as pdf_file:
        pdf_file.write(content)

    # Step 6: Extract text and create chunks.
    try:

        pages = extract_text_from_pdf(file_path)

        total_pages = len(pages)

        total_characters = sum(
            len(page["text"]) for page in pages
        )

        if total_characters == 0:
            raise HTTPException(
                status_code=422,
                detail="No readable text found in PDF"
            )

        chunks = split_text_into_chunks(pages)

        if not chunks:
            raise HTTPException(
                status_code=422,
                detail="No text chunks could be generated from PDF"
            )

        # Step 7: Load embedding model.
        embeddings = load_embedding_model()

        # Step 8: Generate embeddings.
        chunk_texts = [
            chunk["text"] for chunk in chunks
        ]

        vectors = generate_embeddings(
            chunk_texts,
            embeddings
        )

        total_vectors = len(vectors)
        total_chunks = len(chunks)

        # Step 9: Connect to ChromaDB.
        collection = create_vector_store()

        # Step 10: Remove old chunks with the same filename.
        collection.delete(
            where={"source": filename}
        )

        print(
            f"Removed previous stored chunks for: {filename}"
        )

        # Step 11: Store newly processed document.
        total_stored = store_embeddings(
            collection,
            chunks,
            vectors,
            document_id
        )

        print(
            f"Successfully stored {total_stored} chunks "
            f"for {filename}"
        )

        # Step 12: Schedule knowledge graph extraction.
        save_chunks(document_id, chunks)
        start_job(document_id)

        background_tasks.add_task(
            process_knowledge_graph,
            document_id,
            chunks
        )

        print(
            f"Knowledge graph extraction scheduled for {filename}"
        )

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=422,
            detail=f"PDF processing failed: {str(error)}"
        )

    # Step 13: Return processing summary.
    return {
        "filename": filename,
        "document_id": document_id,
        "message": (
            "PDF uploaded and processed successfully. "
            "Knowledge graph extraction started in background."
        ),
        "total_pages": total_pages,
        "total_characters": total_characters,
        "total_chunks": total_chunks,
        "total_vectors": total_vectors,
        "total_stored": total_stored,
        "knowledge_graph_status": "processing"
    }



@router.get("/{document_id}/knowledge-graph")
async def get_knowledge_graph(document_id: str):

    if not re.fullmatch(r"[0-9a-f]{32}", document_id):
        raise HTTPException(status_code=404, detail="Unknown document.")

    # Read this first: a job saves its result before it stops "running".
    processing = document_id in running_jobs

    try:
        status, knowledge = load_graph(document_id)
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read knowledge graph: {str(error)}"
        )

    can_retry = os.path.exists(chunks_path(document_id))

    if status != "completed":
        if processing:
            status = "processing"
        elif status == "not_found":
            if not can_retry:
                raise HTTPException(
                    status_code=404,
                    detail="Knowledge graph not found."
                )
            # Chunks exist but no result: it crashed or was interrupted.
            status = "failed"

    knowledge = knowledge or {}

    return {
        "document_id": document_id,
        "status": status,
        "concepts": knowledge.get("concepts", []),
        "relationships": knowledge.get("relationships", []),
        "missing_chunks": knowledge.get("missing_chunks", 0),
        "total_chunks": knowledge.get("total_chunks", 0),
        "retry_available": (
            can_retry and status in ("incomplete", "failed")
        )
    }


@router.post("/{document_id}/knowledge-graph/retry")
async def retry_knowledge_graph(
    document_id: str,
    background_tasks: BackgroundTasks
):

    if (
        not re.fullmatch(r"[0-9a-f]{32}", document_id)
        or not os.path.exists(chunks_path(document_id))
    ):
        raise HTTPException(
            status_code=404,
            detail="No saved chunks for this document. Upload it again."
        )

    if not start_job(document_id):
        raise HTTPException(
            status_code=409,
            detail="Extraction is already running."
        )

    try:
        if load_graph(document_id)[0] == "completed":
            raise HTTPException(
                status_code=409,
                detail="This knowledge graph is already complete."
            )

        with open(chunks_path(document_id), encoding="utf-8") as file:
            chunks = json.load(file)

    except Exception:
        running_jobs.discard(document_id)
        raise

    background_tasks.add_task(
        process_knowledge_graph,
        document_id,
        chunks
    )

    return {"document_id": document_id, "status": "processing"}
