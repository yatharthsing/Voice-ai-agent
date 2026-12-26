"""Double booking, the waiting list and the human pause."""
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent.graph.build import build_campaign_graph
from agent.graph.state import Tools
from agent.runner import ScriptedCustomer, run_until_human
from tests.conftest import FakeBrain, FakeKB
from tests.test_call import DETAILS, HAPPY


def test_database_refuses_two_visits_in_one_slot(pg):
    with pytest.raises(psycopg.errors.UniqueViolation), psycopg.connect(pg.url) as db:
        db.execute("UPDATE visits SET slot_id = 1 WHERE id = 2")


def test_race_for_the_last_slot_has_one_winner(pg):
    # Day after, 14:00-16:00 has one AC technician. Visits 1, 3 and 8 all want it at once.
    with ThreadPoolExecutor(3) as pool:
        won = list(pool.map(lambda v: pg.move_visit(v, "AC", "day_after", "14:00-16:00"), [1, 3, 8]))
    assert sorted(won) == [False, False, True]


def run_campaign(pg, mongo, scripts):
    graph = build_campaign_graph(Tools(pg, mongo, FakeBrain(DETAILS), FakeKB()), InMemorySaver())
    config = {"configurable": {"thread_id": "c"}, "recursion_limit": 100}
    customers = {v: ScriptedCustomer(scripts.get(v, HAPPY)) for v in range(1, 11)}
    state = run_until_human(graph, {"run_id": "c"}, config, lambda p: customers[p["visit_id"]](p))
    return graph, config, state


def test_every_visit_is_called_once_and_responses_are_not_duplicated(pg, mongo):
    _, _, state = run_campaign(pg, mongo, {})
    assert [r["visit_id"] for r in state["results"]] == list(range(1, 11))
    with psycopg.connect(pg.url) as db:     # 1 key + 3 spoken replies per visit
        assert db.execute("SELECT count(*) FROM call_responses").fetchone()[0] == 40
    assert {r["status"] for r in pg.schedule()} == {"confirmed"}


def test_freed_slots_go_to_the_right_waiting_customers(pg, mongo):
    # Visit 2: Ravi 12-14. Visit 10: Priya 16-18 (repairs everything).
    run_campaign(pg, mongo, {2: {"key": ["2"]}, 10: {"key": ["2"]}})
    filled = {r["customer"]: (r["technician"], r["time_window"])
              for r in pg.schedule() if r["status"] == "tentative"}
    # Neha is high priority, so she is placed first. Deepak is the only one free 16-18.
    assert filled == {"Neha Kapoor": ("Ravi", "12:00-14:00"), "Deepak Yadav": ("Priya", "16:00-18:00")}


def test_campaign_waits_for_the_human_then_uses_the_answer(pg, mongo):
    fire = {"key": ["1"], "problem": ["I see smoke"]}
    graph, config, state = run_campaign(pg, mongo, {1: fire, 6: fire})
    assert state["__interrupt__"][0].value["type"] == "human_review"
    assert pg.schedule()[0]["status"] is None           # nothing published yet

    graph.invoke(Command(resume={"1": "release"}), config)
    rows = {(r["technician"], r["time_window"]): r for r in pg.schedule()}
    assert rows["Ravi", "10:00-12:00"]["customer"] == "Neha Kapoor"
    assert rows["Salim", "12:00-14:00"]["status"] == "on_hold"     # visit 6 was not answered
    assert [c["visit_id"] for c in mongo.human_cases("c")] == [1, 6]


def test_every_scheduled_row_has_a_one_line_reason(pg, mongo):
    run_campaign(pg, mongo, {2: {"key": ["2"]}})
    assert all(r["reason"] and "\n" not in r["reason"] for r in pg.schedule())
