def classify_document(filename: str, content_type: str) -> str:
    name = filename.lower()

    health_keywords = [
        "lab", "report", "blood", "test", "scan",
        "xray", "prescription", "medical", "hospital",
        "doctor", "health"
    ]

    for word in health_keywords:
        if word in name:
            return "health"

    if content_type.startswith("image/") or content_type == "application/pdf":
        return "health"   # safe default for medical uploads

    return "other"
