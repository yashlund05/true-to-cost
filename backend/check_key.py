import os

key = os.environ.get("AQ.Ab8RN6Jib85CLMtKb3CL28mXVbqAS8TSfqYqDjFH6NhtqSZLzQ", "")
print("key set:", bool(key), "| length:", len(key))

from google import genai
from google.genai import types

client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=15000))
try:
    names = [m.name for m in client.models.list()]
    print("models found:", len(names))
    for n in names:
        print(n)
except Exception as e:
    print("ERROR:", type(e).__name__, str(e)[:300])