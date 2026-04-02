from llm.client import call_llm
from prompts.classify_prompt import SYSTEM_PROMPT, EXAMPLES
from utils.cleaner import normalize_key

def classify_document(text: str) -> str:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    for ex in EXAMPLES:
        messages.append({"role": "user", "content": ex["user"]})
        messages.append({"role": "assistant", "content": ex["assistant"]})

    messages.append({"role": "user", "content": text})

    output = call_llm(messages)
    return normalize_key(output)
