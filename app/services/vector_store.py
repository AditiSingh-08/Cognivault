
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
    """Convert text into lowercase word tokens."""
    return re.findall(r"\b[a-z0-9_]+\b", text.lower())


def is_stage_question(question):
    """Identify questions asking for stages, steps, or pipeline phases."""
    pattern = r"\b(stages?|steps?|phases?|pipeline|workflow|sequence)\b"
    return bool(re.search(pattern, question.lower()))


def contains_section_heading(document):
    """
    Detect meaningful uppercase section headings.

    Generic labels such as PARAMETERS and REQUIREMENTS
    are excluded so they do not receive a ranking boost.
    """
    section_keywords = (
        "PREPARATION",
        "CLEANING",
        "FITTING",
        "TRAINING",
        "COMPARISON",
        "EVALUATION",
        "TRIAGE",
        "PREDICTION",
        "VALIDATION",
        "PROCESSING"
    )

    ignored_headings = {
        "FUNCTION SIGNATURE",
        "PARAMETERS",
        "REQUIREMENTS",
        "EXPECTED OUTPUT",
        "RETURN VALUE",
        "TASK",
        "OBJECTIVE",
        "PROBLEM STATEMENT",
        "MAIN BLOCK"
    }

    for line in document.splitlines():
        heading = line.strip()

        if not heading:
            continue

        if heading.upper() in ignored_headings:
            continue

        if (
            heading.isupper()
            and len(heading.split()) <= 7
            and any(keyword in heading for keyword in section_keywords)
        ):
            return True

    return False


def search_similar_chunks(
    collection,
    query_vector,
    question,
    n_results=10,
    source_filename=None,
    candidate_k=21
):
    # 1. Filter chunks by selected document.
    filters = None

    if source_filename:
        filters = {"source": source_filename}

    # 2. Fetch document chunks for keyword retrieval.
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

    # 3. Build BM25 keyword search.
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

    print("\n========== BM25 DEBUG ==========")

    for rank, index in enumerate(bm25_ranking[:10], start=1):
        print(f"\nBM25 RESULT {rank}")
        print("Score:", bm25_scores[index])
        print("Page:", metadatas[index].get("page"))
        print("Chunk:", metadatas[index].get("chunk"))
        print("Text:", documents[index][:250])

    print("\n================================")

    # 4. Perform semantic search.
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

    # 5. Combine semantic and keyword rankings using RRF.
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

    # 6. Give section headings an additional boost
    # when the question asks for stages or steps.
    if is_stage_question(question):
        for index, document in enumerate(documents):
            if contains_section_heading(document):
                doc_id = ids[index]

                fused_scores[doc_id] = (
                    fused_scores.get(doc_id, 0) + 0.02
                )

    # 7. Rank unique document IDs.
    ranked_ids = sorted(
        fused_scores,
        key=fused_scores.get,
        reverse=True
    )

    ranked_ids = ranked_ids[:n_results]

    # 8. Prepare final results.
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

    # 9. Print final retrieval results.
    print("\n========== SECTION-AWARE HYBRID RETRIEVAL ==========")

    for i, doc_id in enumerate(ranked_ids):
        metadata = final_metadatas[i]

        print(f"\nRESULT {i + 1}")
        print("RRF Score:", final_scores[i])
        print("Semantic Distance:", final_distances[i])
        print("Source:", metadata.get("source"))
        print("Page:", metadata.get("page"))
        print("Chunk:", metadata.get("chunk"))
        print("Section Heading:", contains_section_heading(final_documents[i]))
        print("Text:", final_documents[i][:300])

    print("\n====================================================")

    return {
        "ids": [ranked_ids],
        "documents": [final_documents],
        "metadatas": [final_metadatas],
        "distances": [final_distances],
        "rrf_scores": [final_scores]
    }
