"""Shows the best similarity score for questions we can and cannot answer.

Used to choose MIN_SCORE in agent/knowledge.py. Run: python -m scripts.check_retrieval
"""
from agent.knowledge import MIN_SCORE, KnowledgeBase

ANSWERABLE = [
    "What is the visit charge?", "How long is the warranty?", "Can I pay by UPI?",
    "What time do technicians come?", "Do you repair laptops?", "Is cancelling free?",
    "Do I need to be at home?", "How long will the repair visit take?",
    "How much is an AC gas refill?", "Are the spare parts original?",
]
NOT_ANSWERABLE = [
    "How much will the repair cost?", "What is the technician's phone number?",
    "Do you sell new refrigerators?", "Can I get a job at your company?",
    "What is the weather tomorrow?", "Do you have an office in Pune?",
    "Can I get a refund for last month's repair?", "Who won the cricket match?",
]

kb = KnowledgeBase(brain=None)
for title, questions in (("Answer IS in the documents", ANSWERABLE),
                         ("Answer is NOT in the documents", NOT_ANSWERABLE)):
    print(f"\n{title}")
    for question in questions:
        doc, score = kb.retrieve(question)[0]
        gate = "pass" if score >= MIN_SCORE else "stop"
        print(f"  {score:.2f} {gate}  {question:45} -> {doc.metadata['source']}")
