"""The state each graph carries from node to node. Plain dicts, so it can be checkpointed."""
from dataclasses import dataclass
from typing import Any, TypedDict

from agent.db.mongo import Mongo
from agent.db.postgres import Postgres


@dataclass
class Tools:
    """Everything the nodes need from outside. Tests pass in fakes for brain and kb."""
    pg: Postgres
    mongo: Mongo
    brain: Any
    kb: Any


class CallState(TypedDict, total=False):
    """One phone call with one customer."""
    run_id: str
    visit: dict            # id, name, appliance, booked slot
    attempt: int           # how many times we have rung
    say: str               # what the agent says next
    asking: str            # what we are waiting for: key / slot / problem / landmark
    reply: dict            # last thing the customer did: {"kind": ..., "text": ...}
    choice: str | None     # confirm / reschedule
    details: dict          # problem, landmark, language, safety_hazard
    slot_agreed: bool
    current_ok: bool       # may we still offer the time they already have?
    wanted: dict | None    # slot the customer just asked for: {"day", "window"}
    offers: list[dict]     # free slots we just offered
    question: str | None   # question waiting for the FAQ
    open_question: str | None  # question we could not answer
    wrong_keys: int
    unclear: int
    turns: int
    transcript: list[dict]
    outcome: str | None    # confirmed / rescheduled / cancelled / unreachable / human
    reason: str
    priority: str          # normal / urgent


class CampaignState(TypedDict, total=False):
    """The whole day: every call, then the schedule."""
    run_id: str
    to_call: list[int]
    results: list[dict]    # one summary per finished call
    cases: list[dict]      # what a human has to look at
    human_answers: dict    # visit id -> keep / release
    reasons: dict          # visit id -> one-line reason shown in the schedule
