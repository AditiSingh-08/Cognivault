
import os
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

PRIMARY_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")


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



def load_extraction_llm():
    """
    Models for knowledge graph extraction only.

    max_retries=1 means a single attempt: the extractor does its own
    retries so that every request is counted by its rate limiter.
    """

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing from .env")

    level = os.getenv("GEMINI_EXTRACTION_THINKING_LEVEL", "low")

    def build(model_name):
        options = {}

        # thinking_level applies to Gemini 3 and later only.
        if level and model_name.startswith(("gemini-3", "gemini-4")):
            options["thinking_level"] = level

        return ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            streaming=False,
            max_retries=1,
            timeout=90,
            **options
        )

    return {
        "primary": build(PRIMARY_MODEL),
        "fallback": build(FALLBACK_MODEL)
    }


def generate_answer(llm, question, context):
    """Generate a grounded, structured answer using retrieved document context."""



    prompt = f"""
You are Cognivault, an intelligent document question-answering assistant.

Your task is to answer the user's question using ONLY the
retrieved context from the uploaded document.

CORE RULES:

1. Treat the provided context as the source of truth.
2. Do not invent facts or use unsupported external knowledge.
3. Understand the user's question before selecting relevant information.
4. Focus on passages that directly answer the question.
5. Ignore unrelated information even if it contains similar keywords.
6. Preserve important technical terms, names, figures, dates,
   formulas, and terminology exactly as provided.
7. Avoid unnecessary repetition.
8. Do not claim that the document says something unless
   the provided context supports it.

ANSWERING GUIDELINES:

1. For definition or conceptual questions:
   Explain the concept clearly using the document's description.

2. For procedural or workflow questions:
   Present the steps in their original order, preserving
   the document's actual section names where available.

3. For comparison questions:
   Organize the relevant similarities and differences clearly.

4. For numerical or factual questions:
   Preserve the original values, units, dates, and conditions.

5. For questions about specific examples:
   Use only the examples relevant to the question.

6. For summary requests:
   Summarize the main ideas without introducing unsupported details.

7. If the retrieved context is incomplete:
   Answer only the supported portion and clearly mention
   what information is unavailable.

8. If the context does not contain enough information:
   Clearly state that the uploaded document does not provide
   sufficient information to answer the question.

RESPONSE STYLE:

- Start with a direct answer.
- Use headings, bullet points, or numbered lists when useful.
- Keep explanations clear and structured.
- Adjust the level of detail to the user's question.
- Do not force every answer into a fixed format.

DOCUMENT CONTEXT:
{context}

USER QUESTION:
{question}

ANSWER:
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
