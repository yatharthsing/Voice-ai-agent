import json
from pathlib import Path

from agent.schemas import Reading


def test_finetuning_samples_match_the_schema():
    lines = (Path(__file__).parent.parent / "data/finetune_samples.jsonl").read_text().splitlines()
    assert len(lines) == 10
    for line in lines:
        Reading.model_validate_json(json.loads(line)["messages"][-1]["content"])
