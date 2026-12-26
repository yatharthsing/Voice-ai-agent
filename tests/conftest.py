"""Tests use the real databases (docker compose up) but a fake model, so they are fast and
never need an API key. The real model is checked by `python -m agent.cli cases`."""
from datetime import date

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent import config
from agent.db.mongo import Mongo
from agent.db.postgres import Postgres
from agent.graph.build import build_call_graph, plain
from agent.graph.state import Tools
from agent.runner import ScriptedCustomer, run_until_human
from agent.schemas import Reading

DAY = date(2030, 1, 15)
TEST_DB = "shramii_test"


def reading(intent="give_details", **fields) -> Reading:
    blank = dict(problem=None, landmark=None, day="not_said", window="not_said", slot_is_vague=False,
                 safety_hazard=False, question_in_english=None, language="english")
    return Reading(intent=intent, **{**blank, **fields})


class FakeBrain:
    """Returns the reading we prepared for each sentence."""

    def __init__(self, readings):
        self.readings = readings

    def read(self, reply, **_):
        result = self.readings[reply]
        if isinstance(result, Exception):
            raise result
        return result


class FakeKB:
    def answer(self, question):
        if "warranty" in question:
            return {"found": True, "answer": "Labour is covered for 30 days.", "sources": []}
        return {"found": False, "why": "test"}


@pytest.fixture
def pg():
    import psycopg
    base = config.POSTGRES_URL.rsplit("/", 1)[0]
    with psycopg.connect(config.POSTGRES_URL, autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_database WHERE datname=%s", [TEST_DB]).fetchone():
            db.execute(f"CREATE DATABASE {TEST_DB}")
    store = Postgres(DAY, f"{base}/{TEST_DB}")
    store.reset()
    return store


@pytest.fixture
def mongo():
    store = Mongo(name=TEST_DB)
    store.reset()
    return store


@pytest.fixture
def call(pg, mongo):
    """call(visit_id, script, readings) -> final state of one phone call."""
    def _call(visit_id, script, readings=None):
        tools = Tools(pg, mongo, FakeBrain(readings or {}), FakeKB())
        graph = build_call_graph(tools, InMemorySaver())
        return run_until_human(graph, {"run_id": "t", "visit": plain(pg.visit(visit_id))},
                               {"configurable": {"thread_id": "t"}}, ScriptedCustomer(script))
    return _call
