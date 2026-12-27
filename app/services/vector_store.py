
import chromadb
import re

from rank_bm25 import BM25Okapi


def create_vector_store():
    client = chromadb.PersistentClient(path="chroma_db")

    collection = client.get_or_create_collection(
        name="cognivault_documents"
    )

    return collection


def store_embeddings(collection, chunks, vectors, document_id):
    ids = [
        f"{document_id}_page_{chunk['metadata']['page']}_chunk_{chunk['metadata']['chunk']}"
        for chunk in chunks
    ]

    documents = [chunk["text"] for chunk in chunks]

    metadatas = [
        {**chunk["metadata"], "document_id": document_id}
        for chunk in chunks
    ]

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=vectors,
        metadatas=metadatas
    )

    return len(ids)


def tokenize(text):
    return re.findall(r"\b[a-z0-9_]+\b", text.lower())


def is_comprehensive_question(question):
    """
    Identify questions that request complete coverage
    of a document topic.
    """
    patterns = [
        r"\ball\b",
        r"\bevery\b",
        r"\bcomplete\b",
        r"\bentire\b",
        r"\blist\s+(?:all|every)\b",
        r"\bfunctions?\b",
        r"\bstages?\b",
        r"\bsteps?\b",
        r"\bphases?\b",
        r"\bcomponents?\b"
    ]

    question = question.lower()

    return any(
        re.search(pattern, question)
        for pattern in patterns
    )


def search_similar_chunks(
    collection,
    query_vector,
    question,
    n_results=10,
    source_filename=None,
    candidate_k=21
):
    # 1. Filter by selected document.
    filters = None

    if source_filename:
        filters = {"source": source_filename}

    # 2. Fetch all chunks from the selected document.
    stored_data = collection.get(
        where=filters,
        include=["documents", "metadatas"]
    )

    ids = stored_data["ids"]
    documents = stored_data["documents"]
    metadatas = stored_data["metadatas"]

    if not ids:
        return {
            "ids": [[]],
            "documents": [[]],
            "metadatas": [[]],
            "distances": [[]],
            "rrf_scores": [[]]
        }

    # 3. Comprehensive retrieval.
    # Return all chunks so the LLM can identify every
    # relevant item instead of seeing only the top-ranked ones.
    if is_comprehensive_question(question):
        print("COMPREHENSIVE RETRIEVAL ACTIVATED")

        ordered_indices = sorted(
            range(len(ids)),
            key=lambda i: (
                metadatas[i].get("page", 0),
                metadatas[i].get("chunk", 0)
            )
        )

        return {
            "ids": [[ids[i] for i in ordered_indices]],
            "documents": [[documents[i] for i in ordered_indices]],
            "metadatas": [[metadatas[i] for i in ordered_indices]],
            "distances": [[None for _ in ordered_indices]],
            "rrf_scores": [[0.0 for _ in ordered_indices]]
        }

    # 4. Normal hybrid retrieval.
    tokenized_documents = [
        tokenize(document) for document in documents
    ]

    bm25 = BM25Okapi(tokenized_documents)

    tokenized_question = tokenize(question)

    bm25_scores = bm25.get_scores(tokenized_question)

    bm25_ranking = sorted(
        range(len(bm25_scores)),
        key=lambda i: bm25_scores[i],
        reverse=True
    )

    semantic_count = min(candidate_k, len(ids))

    search_params = {
        "query_embeddings": [query_vector],
        "n_results": semantic_count
    }

    if filters:
        search_params["where"] = filters

    semantic_results = collection.query(**search_params)

    semantic_ids = semantic_results["ids"][0]
    semantic_distances = semantic_results["distances"][0]

    # 5. Reciprocal Rank Fusion.
    rrf_constant = 60
    fused_scores = {}

    for rank, doc_id in enumerate(semantic_ids, start=1):
        fused_scores[doc_id] = (
            fused_scores.get(doc_id, 0)
            + 1 / (rrf_constant + rank)
        )

    for rank, index in enumerate(
        bm25_ranking[:candidate_k],
        start=1
    ):
        doc_id = ids[index]

        fused_scores[doc_id] = (
            fused_scores.get(doc_id, 0)
            + 1 / (rrf_constant + rank)
        )

    ranked_ids = sorted(
        fused_scores,
        key=fused_scores.get,
        reverse=True
    )[:n_results]

    document_lookup = dict(zip(ids, documents))
    metadata_lookup = dict(zip(ids, metadatas))
    distance_lookup = dict(zip(semantic_ids, semantic_distances))

    final_documents = [
        document_lookup[doc_id]
        for doc_id in ranked_ids
    ]

    final_metadatas = [
        metadata_lookup[doc_id]
        for doc_id in ranked_ids
    ]

    final_distances = [
        distance_lookup.get(doc_id)
        for doc_id in ranked_ids
    ]

    final_scores = [
        fused_scores[doc_id]
        for doc_id in ranked_ids
    ]

    return {
        "ids": [ranked_ids],
        "documents": [final_documents],
        "metadatas": [final_metadatas],
        "distances": [final_distances],
        "rrf_scores": [final_scores]
    }
