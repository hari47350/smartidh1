SYSTEM_PROMPT = """
You are a document classification assistant.

Classify the document into ONE of:
passport
medical_insurance
health_report
id_card
work_insurance

Return ONLY the document type.
Lowercase.
Underscores only.
"""

EXAMPLES = [
    {
        "user": "Passport No: A1234567 Name: Rajesh Kumar",
        "assistant": "passport"
    },
    {
        "user": "Policy Number: INS-998877 Provider: Star Health",
        "assistant": "medical_insurance"
    }
]
