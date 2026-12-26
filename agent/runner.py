"""Runs a graph and plays the customer's side each time it pauses."""
import json
from pathlib import Path

from langgraph.types import Command

DATA = Path(__file__).parent.parent / "data"


class ScriptedCustomer:
    """Replies from a script. The script lists replies per question, used in order.

    {"key": ["7", "1"], "problem": ["AC not cooling"], ...}
    Special replies: "<no_answer>" and "<hang_up>". Running out of replies means silence.
    """

    def __init__(self, script: dict):
        self.script = {question: list(replies) for question, replies in script.items()}

    def __call__(self, pause: dict) -> dict:
        waiting = self.script.get(pause["asking"], [])
        return as_reply(waiting.pop(0) if waiting else "<no_answer>", pause["asking"])


def as_reply(text: str, asking: str) -> dict:
    if text in ("<no_answer>", "<hang_up>"):
        return {"kind": text.strip("<>"), "text": ""}
    is_key = asking == "key" and len(text.strip()) == 1
    return {"kind": "key" if is_key else "speech", "text": text}


def run_until_human(graph, first_input, config: dict, get_reply, on_turn=None) -> dict:
    """Drive the graph until it finishes or needs a person. Returns the last state."""
    state = graph.invoke(first_input, config)
    while "__interrupt__" in state:
        pause = state["__interrupt__"][0].value
        if pause["type"] != "customer":
            break
        reply = get_reply(pause)
        if on_turn:
            on_turn(pause, reply)
        state = graph.invoke(Command(resume=reply), config)
    return state


def load_json(name: str):
    return json.loads((DATA / name).read_text())
