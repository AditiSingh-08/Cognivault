
from app.services.llm_service import load_llm

print("Loading Gemini through LangChain...", flush=True)

try:
    models = load_llm()

    print("Models loaded successfully!", flush=True)

    for model_name in ("primary", "fallback"):
        print(f"\nTesting {model_name} model...")

        response = models[model_name].invoke(
            "Say hello in one sentence."
        )

        print(response.content)

except Exception as e:
    print("\nError:", type(e).__name__)
    print(str(e))
