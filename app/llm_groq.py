from groq import Groq
import os
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def groq_parse(query):
    prompt = f"""
Convert this query into structured JSON:

Query: {query}

Return ONLY JSON with:
variable, intent, regions, months, year, depth, lat_range, lon_range
"""

    response = client.chat.completions.create(
        model="llama3-70b-8192",
        messages=[{"role": "user", "content": prompt}]
    )

    return response.choices[0].message.content