# # speech/stt_wrapper.py

# import os
# from groq import Groq
# from typing import Optional
# from dotenv import load_dotenv

# # Load environment variables from .env file
# load_dotenv() 

# # Load API key
# GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# # Initialize Groq client globally
# # It is initialized only if the API key is successfully loaded
# client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# def transcribe_audio_groq(audio_file_path: str) -> Optional[str]:
#     """
#     Raw transcription. No prompts, no temperature hacks. 
#     Just raw audio-to-text using Groq's Whisper-large-v3 model.
#     """
#     # Use Groq client only if initialized
#     if not client:
#         print("❌ Groq client not initialized. Check GROQ_API_KEY environment variable.")
#         return None

#     if not os.path.exists(audio_file_path):
#         print(f"❌ Audio file not found: {audio_file_path}")
#         return None

#     print(f"🎧 Sending '{os.path.basename(audio_file_path)}' to Groq...")

#     try:
#         with open(audio_file_path, "rb") as f:
#             audio_bytes = f.read()

#         # Raw call - No prompt, default settings
#         response = client.audio.transcriptions.create(
#             # Pass the file content along with the filename
#             file=(os.path.basename(audio_file_path), audio_bytes),
#             model="whisper-large-v3",
#             response_format="json"
#         )

#         print("✅ Transcription completed.")
#         # Return the raw transcription text
#         return response.text

#     except Exception as e:
#         print(f"❌ Error during transcription: {e}")
#         return None
import os
from groq import Groq

# After revoking the old key, paste your NEW, secure key here.
GROQ_API_KEY = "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"

try:
    client = Groq(api_key=GROQ_API_KEY)
except Exception as e:
    print(f"Error initializing Groq client: {e}")
    client = None


def transcribe_audio_groq(audio_file_path: str) -> str | None:
    """
    Transcribes an audio file using the Groq API with Whisper.
    """
    # This is the corrected safety check.
    if not client:
        print("Groq client could not be initialized. Please check your API key.")
        return None

    if not os.path.exists(audio_file_path):
        print(f"Error: Audio file not found at {audio_file_path}")
        return None

    print(f"Sending {audio_file_path} to Groq for transcription...")
    try:
        with open(audio_file_path, "rb") as file:
            transcription = client.audio.transcriptions.create(
                file=(audio_file_path, file.read()),
                model="whisper-large-v3"
            )
        print("Transcription successful.")
        return transcription.text
    except Exception as e:
        print(f"An error occurred during transcription: {e}")
        return None


# --- Example Usage ---
if __name__ == '__main__':
    sample_file = "test_audio.mp3"

    if os.path.exists(sample_file):
        transcript = transcribe_audio_groq(sample_file)
        if transcript:
            print("\n---  Transcription ---")
            print(transcript)
    else:
        print(
            f"\nSkipping example run: Please create a sample audio file named '{sample_file}' to test the script."
        )
