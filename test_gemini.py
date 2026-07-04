from agent.llm.gemini_client import GeminiClient

gemini = GeminiClient()

response = gemini.ask(
    "Say hello in one sentence."
)

print(response)