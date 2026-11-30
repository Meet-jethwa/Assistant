"""
demo_conversational.py — Interactive Conversational Computer Agent Demo.

Supports both spoken voice commands (via Faster-Whisper + pyttsx3) and interactive text input.
Demonstrates multi-turn dialogue, explain-while-working mode, and confirmation gating.
"""
import argparse
import logging
import sys
from agent.core.conversation import ConversationalAgent

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ConversationalAgent")


def main():
    parser = argparse.ArgumentParser(description="Conversational Computer Agent")
    parser.add_argument("--interactive", action="store_true", help="Run in interactive text mode (stdin/stdout)")
    parser.add_argument("--voice", action="store_true", help="Run with microphone voice input and spoken output")
    parser.add_argument("--whisper-model", default="tiny.en", help="Faster-Whisper model size (tiny.en, base.en)")
    parser.add_argument("--command", default=None, help="Single initial command to process")
    args = parser.parse_args()

    agent = ConversationalAgent(whisper_model=args.whisper_model, enable_tts=args.voice)
    greeting = agent.response_generator.greet()
    print(f"\n[Agent]: {greeting}\n")
    agent.voice.speak(greeting)

    if args.command:
        print(f"[User]: {args.command}")
        turn = agent.step(args.command)
        print(f"[Agent]: {turn.agent_response}\n")
        return

    # Interactive loop
    print("Type or speak your commands. Say 'exit' or 'quit' to end.\n")
    while True:
        try:
            if args.voice:
                print("\n[Listening for speech...]")
                user_text = agent.voice.listen_command(timeout=10)
                if not user_text:
                    continue
                print(f"[User Spoke]: {user_text}")
            else:
                user_text = input("[You]: ").strip()
                if not user_text:
                    continue

            turn = agent.step(user_text)
            print(f"[Agent]: {turn.agent_response}\n")

            if turn.is_exit:
                break

        except (KeyboardInterrupt, EOFError):
            print("\nExiting conversational assistant.")
            break


if __name__ == "__main__":
    main()

