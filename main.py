import sys
from agent.chat import run_agent

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

def main():
    print("🎬 Movie Agent (powered by Groq + TMDB)")
    print("Ask me anything — mood, genre, 'something like X', trending picks...")
    print("Type 'quit' to exit.\n")

    conversation_history = []

    while True:
        user_input = input("You: ").strip()
        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("Bye! Enjoy your movie 🍿")
            break

        conversation_history.append({"role": "user", "content": user_input})

        print("\nAgent: thinking...\n")
        response = run_agent(conversation_history)

        conversation_history.append({"role": "assistant", "content": response})
        print(f"Agent: {response}\n")
        print("-" * 60)


if __name__ == "__main__":
    main()