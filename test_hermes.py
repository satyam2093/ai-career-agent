from agent.hermes import Hermes

hermes = Hermes()

response = hermes.career_advice(
    "How can I become a Data Scientist?"
)

print("---------------")
print(response)
print("---------------")