"""Agent 3: turns call results into tomorrow's schedule.

Every decision here is plain code, not a model. The same calls always give the same
schedule, and each reason can be traced to one rule.
"""
from langgraph.types import interrupt

from agent.graph.state import CampaignState, Tools

# call outcome -> (visit status in PostgreSQL, does the slot become free?)
RULES = {
    "confirmed":   ("confirmed", False),
    "rescheduled": ("rescheduled", False),   # the detail agent already moved the slot
    "cancelled":   ("cancelled", True),
    "unreachable": ("unreachable", True),    # do not send a technician to a maybe-locked home
    "human":       ("on_hold", False),       # keep the slot, send nobody, until a person decides
}


class DecisionAgent:
    def __init__(self, tools: Tools):
        self.tools = tools

    def decide_visits(self, state: CampaignState) -> dict:
        cases, reasons = [], {}
        for call in state["results"]:
            status, release = RULES[call["outcome"]]
            self.tools.pg.set_status(call["visit_id"], status, release)
            reason = call["reason"]
            if release:
                reason += "; slot released"
            if call["open_question"]:
                reason += f"; human to answer: \"{call['open_question']}\""
            needs_human = call["outcome"] == "human" or bool(call["open_question"])
            reasons[str(call["visit_id"])] = reason
            self.tools.mongo.log_decision(
                state["run_id"], call["visit_id"], "decision", customer=call["customer"],
                decision=status, needs_human=needs_human, priority=call["priority"], reason=reason)
            if needs_human:
                cases.append({"visit_id": call["visit_id"], "customer": call["customer"],
                              "priority": call["priority"], "reason": reason,
                              "blocks_visit": call["outcome"] == "human"})
        cases.sort(key=lambda c: c["priority"] != "urgent")
        return {"cases": cases, "reasons": reasons}

    def human_review(self, state: CampaignState) -> dict:
        """Pause until a person answers: {visit_id: "keep" or "release"}."""
        answers = interrupt({"type": "human_review", "cases": state["cases"]})
        return {"human_answers": {str(k): v for k, v in (answers or {}).items()}}

    def apply_review(self, state: CampaignState) -> dict:
        reasons = dict(state["reasons"])
        for case in state["cases"]:
            visit_id = case["visit_id"]
            answer = state["human_answers"].get(str(visit_id))
            if not case["blocks_visit"] or answer not in ("keep", "release"):
                continue                    # no answer yet: it stays on hold
            status = "confirmed" if answer == "keep" else "cancelled"
            self.tools.pg.set_status(visit_id, status, release_slot=answer == "release")
            reasons[str(visit_id)] = f"Human chose to {answer} the visit. Was: {case['reason']}"
            self.tools.mongo.log_decision(state["run_id"], visit_id, "human", customer=case["customer"],
                                          decision=status, needs_human=False, reason=reasons[str(visit_id)])
        return {"reasons": reasons}

    def fill_from_waiting_list(self, state: CampaignState) -> dict:
        """Best waiting customer first; each takes the earliest slot that fits them."""
        reasons = dict(state["reasons"])
        for entry in self.tools.pg.waiting_customers():
            fits = [s for s in self.tools.pg.open_slots(entry["appliance"], "tomorrow")
                    if s["time_window"] in entry["available_windows"]]
            if fits:
                slot = fits[0]
                visit_id = self.tools.pg.book_from_waiting_list(entry, slot["slot_id"])
                rank = "high priority" if entry["priority"] == 1 else "waiting longest among those who fit"
                reason = (f"From waiting list ({rank}): {slot['technician']} repairs {entry['appliance']} "
                          f"and {entry['name']} is free {slot['time_window']}; still needs a confirmation call")
                reasons[str(visit_id)] = reason
            else:
                visit_id = None
                reason = f"{entry['name']} stays on the waiting list: no free slot fits their time and appliance"
            self.tools.mongo.log_decision(
                state["run_id"], visit_id, f"waiting_list:{entry['id']}", customer=entry["name"],
                decision="tentative" if fits else "still_waiting", needs_human=False, reason=reason)
        return {"reasons": reasons}

    def publish_schedule(self, state: CampaignState) -> dict:
        self.tools.pg.publish_schedule({int(k): v for k, v in state["reasons"].items()})
        return {}


def after_decide(state: CampaignState) -> str:
    return "human_review" if state["cases"] else "fill_from_waiting_list"
