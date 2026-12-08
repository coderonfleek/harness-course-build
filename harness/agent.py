
import os
import time
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# Configure the local LLM via LM Studio.
MODEL = os.getenv("LOCAL_MODEL")

client = OpenAI(
    api_key=os.getenv("LOCAL_API_KEY", "lm-studio"),
    base_url=os.getenv("LOCAL_BASE_URL", "http://localhost:1234/v1")
)

EXTRA_BODY = {}


def run():
    """Run the agent's conversation loop until the user quits."""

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
            model=MODEL,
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
