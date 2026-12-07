
import os
import uuid
import pymupdf

from fastapi import APIRouter, UploadFile, File, HTTPException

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


router = APIRouter()

# Folder where uploaded PDFs will be stored
UPLOAD_DIR = "data/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):

    # Step 1: Validate file extension
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    # Step 2: Create safe filename and unique document ID
    filename = os.path.basename(file.filename)
    document_id = uuid.uuid4().hex
    file_path = os.path.join(UPLOAD_DIR, filename)

    # Step 3: Read uploaded PDF
    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded PDF is empty"
        )

    # Step 4: Validate actual PDF content
    try:
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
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

    # Step 5: Save PDF
    with open(file_path, "wb") as pdf_file:
        pdf_file.write(content)

    # Step 6: Extract text and create chunks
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

        # Step 7: Load embedding model
        embeddings = load_embedding_model()

        # Step 8: Generate embeddings
        chunk_texts = [
            chunk["text"] for chunk in chunks
        ]

        vectors = generate_embeddings(
            chunk_texts,
            embeddings
        )

        total_vectors = len(vectors)
        total_chunks = len(chunks)

        # Step 9: Connect to ChromaDB
        collection = create_vector_store()

        # Step 10: Remove old chunks with the same filename
        collection.delete(
            where={"source": filename}
        )

        print(
            f"Removed previous stored chunks for: {filename}"
        )

        # Step 11: Store the newly processed document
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

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=422,
            detail=f"PDF processing failed: {str(error)}"
        )

    # Step 12: Return processing summary
    return {
        "filename": filename,
        "document_id": document_id,
        "message": "PDF uploaded and processed successfully",
        "total_pages": total_pages,
        "total_characters": total_characters,
        "total_chunks": total_chunks,
        "total_vectors": total_vectors,
        "total_stored": total_stored
    }
