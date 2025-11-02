import os
import time
from dotenv import load_dotenv

import speech_recognition as sr
import pyttsx3

from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_community.chat_message_histories import ChatMessageHistory

# Load .env file
load_dotenv()
OPENAI_KEY = os.getenv("OPENAI_API_KEY")

# Initialize OpenAI LLM (chat-based model)
llm = ChatOpenAI(
    model="gpt-4o-mini",   # or gpt-4o / gpt-4-turbo / gpt-3.5-turbo
    api_key=OPENAI_KEY,
    temperature=0.7
)

chat_history = ChatMessageHistory()

engine = pyttsx3.init()
engine.setProperty("rate", 160)

recognizer = sr.Recognizer()

def speak(text: str):
    try:
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print(f"🔈 TTS error: {e}")

def listen() -> str:
    with sr.Microphone() as source:
        print("🎤 Listening...")
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        audio = recognizer.listen(source)
    try:
        query = recognizer.recognize_google(audio)
        print(f"🗣️ You said: {query}")
        return query.strip()
    except sr.UnknownValueError:
        print("❓ I could not understand. Please try again.")
        return ""
    except sr.RequestError:
        print("⚠️ Google Speech Recognition service not available.")
        return ""

prompt = PromptTemplate(
    input_variables=["chat_history", "question"],
    template="Previous Conversation:\n{chat_history}\n\nUser: {question}\nAI:"
)

def run_chain(question: str) -> str:
    chat_history_text = "\n".join(
        f"{msg.type.capitalize()}: {msg.content}" for msg in chat_history.messages
    )
    response = llm.invoke(
        prompt.format(chat_history=chat_history_text, question=question)
    )
    # Ensure response is string
    if not isinstance(response, str):
        response = getattr(response, "content", str(response))
    chat_history.add_user_message(question)
    chat_history.add_ai_message(response)
    return response

if __name__ == "__main__":
    speak("Hello! I am your AI Assistant. How can I help you?")
    while True:
        query = listen()
        if not query:
            continue
        if query.lower() in {"exit", "stop", "quit"}:
            speak("Exiting agent. Goodbye!")
            break
        try:
            ai_response = run_chain(query)
            print(f"🤖 AI: {ai_response}")
            speak(ai_response)
        except Exception as e:
            print(f"❌ Error: {e}")
            speak("I ran into an error processing that.")
            time.sleep(1.0)
