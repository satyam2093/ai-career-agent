from agent.hermes import Hermes

resume = """
Python
SQL
Power BI
Machine Learning
Pandas
NumPy
"""

hermes = Hermes()

analysis = hermes.analyze_resume(resume)

print(analysis)