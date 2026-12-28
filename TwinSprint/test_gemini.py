from google import genai
from dotenv import dotenv_values
from pathlib import Path

env = dotenv_values(Path(__file__).resolve().parent.parent / ".env")

client = genai.Client(api_key=env["GEMINI_API_KEY"])

response = client.interactions.create(
    model="gemini-helium",
    input="Explain primary key in DBMS in simple words."
)

print("Gemini API connected successfully!")
print(response.output_text)