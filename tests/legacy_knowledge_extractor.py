
import json
import re
import time
import os

from app.services.llm_service import load_llm


def parse_json_response(raw_output):
    if isinstance(raw_output, list):
        raw_output = "\n".join(
            item.get("text", "")
            for item in raw_output
            if isinstance(item, dict) and item.get("type") == "text"
        )

    if not isinstance(raw_output, str):
        raise ValueError("Unsupported Gemini response format.")

    raw_output = raw_output.strip()
    raw_output = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw_output,
        flags=re.IGNORECASE
    ).strip()

    start = raw_output.find("{")
    end = raw_output.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("No JSON object found.")

    return json.loads(raw_output[start:end + 1])


def extract_knowledge_from_chunks(chunks):
    if not chunks:
        return {"concepts": [], "relationships": []}

    llm = load_llm()
    concepts = {}
    relationships = {}

    for index, chunk in enumerate(chunks, start=1):

        # Keep requests below the Gemini free-tier rate limit.
        if index > 1:
            time.sleep(5)

        text = chunk["text"]
        metadata = chunk["metadata"]

        prompt = f"""
Extract meaningful concepts and relationships ONLY from this document text.

Rules:
- Never invent information.
- Use concise, consistent concept names.
- Relationships must be directly supported by the text.
- Return valid JSON only.

Required format:
{{
  "concepts": [
    {{"name": "Concept", "description": "Short explanation"}}
  ],
  "relationships": [
    {{"source": "Concept A", "target": "Concept B", "relationship": "uses"}}
  ]
}}

DOCUMENT TEXT:
{text}
"""

        response_data = None

        for model_name in ("primary", "fallback"):
            try:
                print(
                    f"Processing chunk {index}/{len(chunks)} "
                    f"using {model_name} model..."
                )

                response = llm[model_name].invoke(prompt)
                response_data = parse_json_response(response.content)

                if not isinstance(response_data, dict):
                    raise ValueError("Invalid JSON response.")

                if not isinstance(response_data.get("concepts", []), list):
                    raise ValueError("Invalid concepts list.")

                if not isinstance(response_data.get("relationships", []), list):
                    raise ValueError("Invalid relationships list.")

                break

            except Exception as error:
                error_text = str(error).lower()
                print(f"{model_name} failed: {error}")

                # A quota error affects the project/model quota.
                # Don't immediately call another model and worsen it.
                if any(term in error_text for term in (
                    "429", "quota", "resource_exhausted",
                    "rate limit", "too many requests"
                )):
                    print("Gemini quota limit reached. Stopping extraction.")
                    return {
                        "concepts": list(concepts.values()),
                        "relationships": list(relationships.values())
                    }

                response_data = None

                if model_name == "primary":
                    print("Trying fallback model...")
                    time.sleep(2)

        if response_data is None:
            print(f"Skipping chunk {index}.")
            continue

        chunk_concepts = {}

        for concept in response_data.get("concepts", []):
            if not isinstance(concept, dict):
                continue

            name = concept.get("name", "")
            description = concept.get("description", "")

            if not isinstance(name, str) or not name.strip():
                continue

            name = name.strip()
            key = name.casefold()

            if key not in concepts:
                concepts[key] = {
                    "id": re.sub(r"[^a-z0-9]+", "_", key).strip("_"),
                    "name": name,
                    "description": (
                        description.strip()
                        if isinstance(description, str) else ""
                    ),
                    "references": []
                }

            reference = {
                "source": metadata.get("source", "Unknown"),
                "page": metadata.get("page")
            }

            if reference not in concepts[key]["references"]:
                concepts[key]["references"].append(reference)

            chunk_concepts[key] = concepts[key]["id"]

        for relationship in response_data.get("relationships", []):
            if not isinstance(relationship, dict):
                continue

            source = relationship.get("source", "")
            target = relationship.get("target", "")
            relation = relationship.get("relationship", "")

            if not all(
                isinstance(value, str) and value.strip()
                for value in (source, target, relation)
            ):
                continue

            source_key = source.strip().casefold()
            target_key = target.strip().casefold()
            relation = relation.strip()

            if source_key not in chunk_concepts:
                continue

            if target_key not in chunk_concepts:
                continue

            key = (source_key, target_key, relation.casefold())

            reference = {
                "source": metadata.get("source", "Unknown"),
                "page": metadata.get("page")
            }

            if key not in relationships:
                relationships[key] = {
                    "source": chunk_concepts[source_key],
                    "target": chunk_concepts[target_key],
                    "relationship": relation,
                    "references": []
                }

            if reference not in relationships[key]["references"]:
                relationships[key]["references"].append(reference)

    return {
        "concepts": list(concepts.values()),
        "relationships": list(relationships.values())
    }


def save_knowledge_graph(document_id, knowledge):
    os.makedirs("data/knowledge_graphs", exist_ok=True)

    file_path = os.path.join(
        "data",
        "knowledge_graphs",
        f"{document_id}.json"
    )

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(knowledge, file, indent=4, ensure_ascii=False)

    print(f"Knowledge graph saved: {file_path}")
    return file_path
