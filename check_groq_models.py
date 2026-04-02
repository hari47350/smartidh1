from groq import Groq
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize Groq client
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# List all models available to your API key
models = client.models.list()
print("Available models:")
for m in models:
    print(m)

