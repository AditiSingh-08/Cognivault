import os
from dotenv import load_dotenv
from google import genai
import time

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GOOGLE_API_KEY"),
    http_options={"timeout": 120000}
)

print("Sending request to Gemini...", flush=True)

start = time.time()

try:
    response = client.models.generate_content(
        model="gemini-4-hydrogen",
        contents="Say hello in one sentence."
    )

    print("Gemini response:", response.text)
    print("Time taken:", round(time.time() - start, 2), "seconds")

except Exception as e:
    print("Error:", type(e).__name__, str(e))