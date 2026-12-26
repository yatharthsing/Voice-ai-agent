"""MongoDB: call transcripts, extracted JSON and agent decision logs."""
from datetime import datetime, timezone

from pymongo import MongoClient

from agent import config


class Mongo:
    def __init__(self, url: str = config.MONGO_URL, name: str = config.MONGO_DB):
        self.db = MongoClient(url, serverSelectionTimeoutMS=5000)[name]

    def reset(self):
        for name in ("transcripts", "extractions", "decision_logs"):
            self.db[name].drop()

    def _save(self, collection: str, key: dict, document: dict):
        # Upsert: if a node runs twice after a crash, we overwrite instead of duplicating.
        document = {**document, "saved_at": datetime.now(timezone.utc)}
        self.db[collection].update_one(key, {"$set": document}, upsert=True)

    def save_call(self, run_id: str, visit_id: int, transcript: list, extracted: dict, outcome: str):
        key = {"run_id": run_id, "visit_id": visit_id}
        self._save("transcripts", key, {"turns": transcript, "outcome": outcome})
        self._save("extractions", key, extracted)

    def log_decision(self, run_id: str, visit_id: int | None, agent: str, **fields):
        self._save("decision_logs", {"run_id": run_id, "visit_id": visit_id, "agent": agent}, fields)

    def latest_run(self) -> str | None:
        last = self.db.decision_logs.find_one(sort=[("saved_at", -1)])
        return last and last["run_id"]

    def human_cases(self, run_id: str) -> list[dict]:
        """The query the brief asks for: cases sent to a human, urgent ones first."""
        cases = self.db.decision_logs.find(
            {"run_id": run_id, "agent": "decision", "needs_human": True},
            {"_id": 0, "visit_id": 1, "customer": 1, "priority": 1, "reason": 1},
        )
        return sorted(cases, key=lambda c: (c["priority"] != "urgent", c["visit_id"]))
