
import os
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

PRIMARY_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash")


def create_model(model_name, api_key):
    """Create a Gemini model instance."""

    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        streaming=False,
        max_retries=2
    )


def load_llm():
    """Load the primary and fallback Gemini models."""

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing from .env")

    primary_llm = create_model(PRIMARY_MODEL, api_key)
    fallback_llm = create_model(FALLBACK_MODEL, api_key)

    return {
        "primary": primary_llm,
        "fallback": fallback_llm
    }



def generate_answer(llm, question, context):
    """Generate a grounded, structured answer using retrieved document context."""

    prompt = f"""
You are Cognivault, an intelligent document assistant.

Your task is to answer questions accurately using ONLY the
document context provided below.

IMPORTANT INSTRUCTIONS:

1. Treat the provided context as the source of truth.
2. Do not invent information or introduce facts from outside the document.
3. When the question asks about stages, steps, phases, or a pipeline:
   - Identify the relevant section headings in the context.
   - Present each distinct stage separately.
   - Preserve the original order described in the document.
   - Use the document's actual section names.
   - Explain what each stage does using its requirements,
     function signatures, parameters, and return values where relevant.
4. Do not mistake the MAIN BLOCK or overall objective for an
   individual processing stage unless the document explicitly says so.
5. Do not combine two distinct stages into one.
6. If the context contains only some stages, explain those stages
   and clearly identify which information is missing.
7. Avoid repeating the same information in multiple stages.
8. Use clear headings and numbered lists for multi-stage explanations.
9. Keep technical names, function names, and parameter names
   exactly as they appear in the document.

Context:
{context}

Question:
{question}

Answer:
"""

    models = [
        ("primary", llm["primary"]),
        ("fallback", llm["fallback"])
    ]

    errors = []

    for model_type, model in models:
        try:
            print(f"GEMINI: Trying {model_type} model...")

            response = model.invoke(prompt)
            answer = response.content

            if isinstance(answer, list):
                answer = "\n".join(
                    item["text"]
                    for item in answer
                    if isinstance(item, dict)
                    and item.get("type") == "text"
                )

            if not answer or not answer.strip():
                raise ValueError("Gemini returned an empty response.")

            print(f"GEMINI: {model_type} model succeeded.")

            return answer.strip()

        except Exception as error:
            print(
                f"GEMINI {model_type.upper()} ERROR:",
                repr(error)
            )

            errors.append(f"{model_type}: {error}")

            if model_type == "primary":
                print("GEMINI: Switching to fallback model...")
                time.sleep(2)

    raise RuntimeError(
        "Both Gemini models failed. " + " | ".join(errors)
    )
