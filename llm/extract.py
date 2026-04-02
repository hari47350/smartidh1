import json
from llm.client import call_llm
from prompts.extract_prompt import build_extraction_prompt

def extract_fields(text, doc_type, fields):
    system_prompt = build_extraction_prompt(doc_type, fields)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": text}
    ]

    response = call_llm(messages)
    return json.loads(response)
