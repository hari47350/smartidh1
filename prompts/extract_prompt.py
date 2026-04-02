def build_extraction_prompt(doc_type, fields):
    return f"""
You are an information extraction assistant.

Document type: {doc_type}

Extract ONLY the following fields:
{", ".join(fields)}

Rules:
- Output strictly JSON
- Missing fields must be empty string ""
- No extra keys
"""
