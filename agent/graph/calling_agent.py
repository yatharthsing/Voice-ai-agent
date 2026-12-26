"""Agent 1: rings the customer and handles the 1 / 2 / 3 menu."""
from langgraph.types import interrupt

from agent import config
from agent.graph.state import CallState, Tools

MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
KEY_MEANING = {"1": "confirm", "2": "cancel", "3": "reschedule"}


def wait_for_customer(state: CallState) -> dict:
    """Pause the graph until the customer does something.

    This node only waits. LangGraph runs a paused node again from its first line when it
    resumes, so a database write placed here would happen twice.
    """
    reply = interrupt({"type": "customer", "visit_id": state["visit"]["id"],
                       "customer": state["visit"]["name"],
                       "say": state["say"], "asking": state["asking"]})
    turns = [{"speaker": "agent", "text": state["say"]},
             {"speaker": "customer", "text": reply.get("text") or f"[{reply['kind']}]"}]
    return {"reply": reply, "turns": state["turns"] + 1,
            "transcript": state["transcript"] + turns}


class CallingAgent:
    def __init__(self, tools: Tools):
        self.tools = tools

    def dial(self, state: CallState) -> dict:
        visit = state["visit"]
        start = {"attempt": 1, "choice": None, "details": {}, "slot_agreed": False,
                 "current_ok": True, "wanted": None,
                 "offers": [], "question": None, "open_question": None, "wrong_keys": 0,
                 "unclear": 0, "turns": 0, "transcript": [], "outcome": None, "reason": "",
                 "priority": "normal", "asking": "key"}
        if visit["do_not_call"]:
            return {**start, "outcome": "human", "say": "",
                    "reason": "Customer has opted out of calls, so we did not ring"}
        greeting = (f"Hello {visit['name']}, this is the appliance repair service about your "
                    f"{visit['appliance']} visit tomorrow, {visit['time_window']}. {MENU}")
        return {**start, "say": greeting}

    def handle_key(self, state: CallState) -> dict:
        visit, reply = state["visit"], state["reply"]
        kind, text = reply["kind"], (reply.get("text") or "").strip()

        if kind == "speech":                    # they talked instead of pressing a key
            return {}                           # the detail agent will save and read it

        meaning = KEY_MEANING.get(text, "wrong_key") if kind == "key" else kind
        self.tools.pg.save_response(visit["id"], state["attempt"], "key", meaning, text or None)

        if meaning in ("no_answer", "hang_up"):
            if state["attempt"] < config.MAX_DIAL_ATTEMPTS:
                return {"attempt": state["attempt"] + 1}      # same greeting, ring again
            return {"outcome": "unreachable", "say": "",
                    "reason": f"No answer after {config.MAX_DIAL_ATTEMPTS} calls"}
        if meaning == "wrong_key":
            wrong = state["wrong_keys"] + 1
            if wrong >= config.MAX_KEY_TRIES:
                return {"wrong_keys": wrong, "outcome": "human",
                        "say": "I could not understand your choice. A colleague will contact you.",
                        "reason": f"Pressed a wrong key {wrong} times"}
            return {"wrong_keys": wrong, "say": f"Sorry, {text} is not an option. {MENU}"}
        if meaning == "cancel":
            return {"outcome": "cancelled", "reason": "Customer pressed 2 to cancel",
                    "say": "Your visit is cancelled, free of charge. Thank you for telling us."}
        if meaning == "confirm":
            return {"choice": "confirm", "say": "Thank you, your visit is confirmed."}
        return {"choice": "reschedule", "current_ok": False, "say": "Sure, let us find another time."}


def after_dial(state: CallState) -> str:
    return "end_call" if state["outcome"] else "wait_for_key"


def after_key(state: CallState) -> str:
    if state["outcome"]:
        return "end_call"
    if state["reply"]["kind"] == "speech":
        return "understand"
    return "ask_next" if state["choice"] else "wait_for_key"
