"""
demo_voice.py — Voice-driven entry point for the computer-agent.
Listens for spoken commands, executes GUI actions via the agent loop,
and provides spoken feedback at each milestone.
"""
import time
import argparse
import logging
from agent.core.voice import VoiceInterface
from agent.core.loop import run_agent_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("VoiceAgent")


def main():
    parser = argparse.ArgumentParser(description="Voice-driven Computer Agent")
    parser.add_argument("--model-size", default="tiny.en", help="Whisper model size (tiny.en, base.en)")
    parser.add_argument("--max-steps", type=int, default=20, help="Maximum execution steps")
    parser.add_argument("--test-audio", default=None, help="Optional WAV file path for headless testing")
    parser.add_argument("--task", default=None, help="Optional fallback task text if microphone is absent")
    args = parser.parse_args()

    voice = VoiceInterface(model_size=args.model_size)
    voice.speak("Voice interface active. Ready for your command.")

    # 1. Listen for voice instruction or use override
    if args.task:
        instruction = args.task
        voice.speak(f"Command provided: {instruction}")
    else:
        instruction = voice.listen_command(timeout=10, audio_file_override=args.test_audio)

    if not instruction:
        voice.speak("Exiting setup due to missing instruction.")
        return

    # 2. Spoken status update before starting GUI execution
    voice.speak("Processing desktop actions now. Please observe the virtual desktop.")

    # 3. Execute main Look-Think-Act-Guard agent loop
    start_time = time.time()
    result = run_agent_loop(
        task_prompt=instruction,
        max_steps=args.max_steps,
    )
    elapsed = round(time.time() - start_time, 1)

    # 4. Spoken completion report
    if result and getattr(result, "success", False):
        voice.speak(f"Task successfully completed in {elapsed} seconds.")
    else:
        stopped = getattr(result, "stopped_reason", "Safety guard or timeout") if result else "Execution ended"
        voice.speak(f"Task execution finished: {stopped}.")


if __name__ == "__main__":
    main()

