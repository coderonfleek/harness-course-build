import os
import json
import time
import ssl
import httpx
import truststore

from dotenv import load_dotenv
from openai import OpenAI
from harness.tools.registry import registry, Tool
load_dotenv()

EXTRA_BODY = {}

# Placeholder values that must not be sent to a real API.
_MISSING_KEYS = {"", "sk-your-key-goes-here", "your-key-goes-here"}

# Each option is an OpenAI-compatible endpoint, so the conversation loop
# stays the same. Claude uses Anthropic's compatibility API.
PROVIDERS = {
    "1": {
        "label": "OpenAI",
        "api_key_env": "OPENAI_API_KEY",
        "model_env": "OPENAI_MODEL",
        "default_model": "gpt-4.1",
        "base_url_env": "OPENAI_BASE_URL",
        "default_base_url": None,
    },
    "2": {
        "label": "Claude",
        "api_key_env": "ANTHROPIC_API_KEY",
        "model_env": "ANTHROPIC_MODEL",
        "default_model": "claude-sonnet-5-5",
        "base_url_env": "ANTHROPIC_BASE_URL",
        "default_base_url": "https://api.anthropic.com/v1/",
    },
    "3": {
        "label": "Modello locale",
        "api_key_env": "LOCAL_API_KEY",
        "default_api_key": "lm-studio",
        "model_env": "LOCAL_MODEL",
        "default_model": "qwen/qwen3.8-27b",
        "base_url_env": "LOCAL_BASE_URL",
        "default_base_url": "http://localhost:1234/v1",
    },
}


def _env_value(name, default=""):
    return os.getenv(name, default).strip()


def _api_key(provider):
    fallback = provider.get("default_api_key", "")
    return _env_value(provider["api_key_env"], fallback)


def _model_name(provider):
    return _env_value(provider["model_env"], provider["default_model"]) or provider["default_model"]


def _base_url(provider):
    configured = _env_value(provider["base_url_env"])
    return configured or provider["default_base_url"]


def choose_backend():
    """Ask which API to use, then return a client and the model name."""

    print("Quale modello vuoi usare?\n")
    for key, provider in PROVIDERS.items():
        model = _model_name(provider)
        key_state = "chiave presente" if _api_key(provider) not in _MISSING_KEYS else "chiave mancante in .env"
        print(f"  {key}) {provider['label']} — {model} ({key_state})")
    print()

    while True:
        choice = input("scelta > ").strip().lower()
        if choice in {"quit", "exit"}:
            return None

        provider = PROVIDERS.get(choice)
        if provider is None:
            print("Scegli 1 (OpenAI), 2 (Claude) o 3 (modello locale).\n")
            continue

        api_key = _api_key(provider)
        if api_key in _MISSING_KEYS:
            print(
                f"Manca {provider['api_key_env']} in .env. "
                "Aggiungi la chiave e riprova.\n"
            )
            continue

        model = _model_name(provider)
        client_kwargs = {"api_key": api_key}
        base_url = _base_url(provider)
        if base_url:
            client_kwargs["base_url"] = base_url

        ssl_context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        client_kwargs["http_client"] = httpx.Client(verify=ssl_context)
        client = OpenAI(**client_kwargs)
        print(f"\nUso {provider['label']} ({model}).\n")
        return client, model


def run():
    """Run the agent's conversation loop until the user quits."""

    selected = choose_backend()
    if selected is None:
        print("Goodbye.")
        return

    client, model = selected

    # The conversation history. This is the entire memory of the agent.
    # Every turn, we append to it and send the whole thing to the model.
    messages = []

    print("Agent ready. Type 'quit' or 'exit' to leave.\n")

    while True:

        # 1. Get input from the user
        user_input = input("you > ").strip()

        # 2. Allow the user to leave cleanly
        if user_input in {"quit", "exit"}:
            print("Goodbye.")
            break

        # Skip empty lines without making a model call
        if not user_input:
            continue

        # 3. Append the user's message to the history
        messages.append({
            "role": "user",
            "content": user_input
        })

        # 4. Call the model with the full conversation so far
        request_started_at = time.perf_counter()
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            extra_body=EXTRA_BODY
        )
        response_received_at = time.perf_counter()
        processing_time = response_received_at - request_started_at

        # 5. Extract the assistant's reply
        assistant_message = response.choices[0].message.content

        # 6. Append the assistant's reply to the history
        messages.append({
            "role": "assistant",
            "content": assistant_message
        })

        # 7. Show the user
        print(
            f"\nagent > [Tempo di elaborazione: {processing_time:.2f} secondi]\n"
            f"{assistant_message}\n"
        )


if __name__ == "__main__":
    run()
