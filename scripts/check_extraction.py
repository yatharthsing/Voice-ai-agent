"""Runs the 10 JSONL samples through the current model and compares the exact fields.

Free text (problem, landmark) is only checked for being present or absent.
Run: python -m scripts.check_extraction
"""
import json
from pathlib import Path

from agent import config
from agent.llm import Brain

EXACT = ("intent", "day", "window", "slot_is_vague", "safety_hazard", "language")
PRESENT = ("problem", "landmark", "question_in_english")

brain, right, total = Brain(), 0, 0
for line in (Path(__file__).parent.parent / "data/finetune_samples.jsonl").read_text().splitlines():
    _, user, target = json.loads(line)["messages"]
    asked, reply = user["content"].removeprefix("Agent asked: ").split("\nCustomer replied: ")
    want = json.loads(target["content"])
    got = brain.read(appliance="appliance", asked=asked, reply=reply).model_dump()
    wrong = [f"{f}: got {got[f]!r}, want {want[f]!r}" for f in EXACT if got[f] != want[f]]
    wrong += [f"{f}: got {got[f]!r}, want {want[f]!r}" for f in PRESENT if bool(got[f]) != bool(want[f])]
    total += len(EXACT) + len(PRESENT)
    right += len(EXACT) + len(PRESENT) - len(wrong)
    print("ok  " if not wrong else "MISS", reply, *wrong, sep="\n       " if wrong else " ", flush=True)
print(f"\n{config.LLM_MODEL}: {right}/{total} fields correct")
