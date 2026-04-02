import openai

openai.api_key = "YOUR_API_KEY"

def call_llm(messages, model="gpt-4o", temperature=0):
    response = openai.ChatCompletion.create(
        model=model,
        messages=messages,
        temperature=temperature
    )
    return response.choices[0].message.content.strip()
