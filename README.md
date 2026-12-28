# Voice AI agent for repair visit confirmation

An appliance repair service has 10 visits tomorrow, 3 technicians and 4 people on a waiting list. This project calls each customer (as a text simulation), confirms or moves the visit, collects details in Hindi or English, builds tomorrow's schedule, and sends anything risky or unclear to a person.

**The main idea: the language model only understands language. Plain code makes every decision.** The model turns "parso subah 11 baje" into `{"day": "day_after", "window": "10:00-12:00"}`. Whether that slot is free, who gets it, and what goes to a human is decided by code and by PostgreSQL.

| Document | What is in it |
|---|---|
| [demo/shramii-demo.mp4](demo/shramii-demo.mp4) | Demo video, 2 min 44 s, captions only. Real run output shown as slides |
| [docs/flow-diagram.md](docs/flow-diagram.md) | Both LangGraph graphs |
| [docs/integration-design.md](docs/integration-design.md) | One-page design for an existing booking platform |
| [results/test_cases.md](results/test_cases.md) | Full transcript and result of each of the 8 test cases |
| [results/sample_campaign.md](results/sample_campaign.md) | A full run: schedule, human cases, one MongoDB document |
| [data/finetune_samples.jsonl](data/finetune_samples.jsonl) | 10 training examples |

**Still pending: the two LangSmith traces.** The tracing code is in place (`python -m agent.cli traces --share`), but no successful trace has been recorded yet. The links will be added here.

## Setup

You need Python 3.11+ and Docker.

```bash
docker compose up -d                      # PostgreSQL on 5433, MongoDB on 27018
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                      # then add your GROQ_API_KEY (free)
pytest                                    # needs the databases, not the key
```

The first run downloads a 220 MB embedding model. To use no API key at all, install [Ollama](https://ollama.com), pull a model, and set `LLM_MODEL=ollama:<model>`.

## Run

```bash
python -m agent.cli chat --visit 1        # you play the customer
python -m agent.cli cases                 # the 8 test cases -> results/test_cases.md
python -m agent.cli campaign              # call all 10 customers, then pause for a human
python -m agent.cli review 4=release 6=keep   # the human answers; schedule is published
python -m agent.cli show                  # schedule, human cases, one MongoDB document
python -m agent.cli traces --share        # one good and one failed LangSmith trace
```

`chat`, `cases`, `campaign` and `traces` reset the mock data first.

The saved results were made with local Gemma 3 models in Ollama, so anyone can repeat them without a key. Each result file names its model. The Groq model in `.env.example` is only a suggested default; the saved results do not come from it. Running `cases` again replaces `results/test_cases.md`.

## The three agents

| Agent | File | Job |
|---|---|---|
| Calling | `agent/graph/calling_agent.py` | Rings, plays the 1/2/3 menu, saves every response |
| Detail | `agent/graph/detail_agent.py` | Understands free text, answers questions, books a new slot |
| Decision | `agent/graph/decision_agent.py` | Sets each visit's result, asks a human, fills gaps, publishes |

`agent/graph/build.py` connects them. The graph pauses with LangGraph's `interrupt()` in two places: when waiting for the customer, and when waiting for a human reviewer. Its state is saved in PostgreSQL after every step, so `review` can continue the campaign in a new process hours later.

## What happens in each situation

| Situation | Result |
|---|---|
| Wrong key | Saved, asked again; after 3, a human |
| No answer | Rung twice, then `unreachable` and the slot is released |
| Changes their mind after pressing 1 | The latest statement wins |
| Vague time ("after lunch, maybe") | Asked once for an exact time, then a human. Never guessed |
| Slot is full | Told so, and offered free slots |
| Wants to move but nothing is free | Human, and they keep the old slot meanwhile |
| Burning smell, smoke, shock | Told to switch it off; urgent human case, logged at once |
| Question not in the FAQ | "I do not have that information"; a human follows up; the visit can still be confirmed |
| "Do not call me again" | Opt-out saved; never rung again; a human decides the visit without phoning |
| Model is down | 3 tries, then a human |

A human case is `on_hold`: the slot is kept, but no technician goes until a person decides.

## Why each kind of data is in that database

**PostgreSQL** holds customers, visits, technicians, waiting list, call responses and the schedule. These are facts with fixed columns that refer to each other, and mistakes cost money. We need foreign keys, transactions and the unique constraint below.

**MongoDB** holds transcripts, extracted JSON and decision logs. Each call is one nested document of a different length, written once and read whole. The extracted fields will change as the prompt changes, and MongoDB needs no migration for that.

**No double booking.** `visits.slot_id` is `UNIQUE`, so the database itself refuses a second visit in the same technician slot. Checking in Python first would not be enough, because two calls can both see "free" at the same moment. Moving a visit is one `UPDATE`, so the old slot is released and the new one taken together. `tests/test_schedule.py` races three calls for one slot and exactly one wins.

Table schema: [agent/db/schema.sql](agent/db/schema.sql). Schedule by technician: [agent/db/schedule_query.sql](agent/db/schedule_query.sql). Cases sent to a human, in the MongoDB shell:

```js
db.decision_logs.find({ agent: "decision", needs_human: true })
```

## RAG

The FAQ and price list are split at each heading, so one chunk is one complete question. Chunks are embedded with a small multilingual model on the CPU and kept in memory, which is enough for 14 chunks. A question must pass two gates:

1. **Similarity.** If the best chunk scores below 0.35, we do not know. This stops unrelated questions.
2. **Grounding.** The model sees only the retrieved text and must say whether it contains the answer.

Gate 1 alone is not enough. "How much will the repair cost?" scores 0.44 because the documents talk about repairs and prices, but none of them gives that answer. Run `python -m scripts.check_retrieval` to see the scores behind the 0.35.

## Fine-tuning samples

`data/finetune_samples.jsonl` has 10 examples in the chat format. A test checks each one against the same Pydantic schema the agent uses. They also work as a small check of any model: `python -m scripts.check_extraction`.

## Known limits

- Calls are simulated in text. There is no real telephony or speech recognition.
- Calls run one after another. In production each call would be its own graph run.
- Waiting list customers are placed as `tentative`; they still need a confirmation call.
- The waiting list is filled greedily, by priority. That is easy to explain but may not always fill the most slots.
- The hazard rule also fires on "there is no burning smell". That is deliberate: a needless check is cheaper than a missed fire.
- PostgreSQL and MongoDB do not share a transaction. PostgreSQL is written first, so a booking is never lost. Saving a call is retried 3 times; if MongoDB stays down, the run stops with an error at that step, with its state saved. The integration design adds an outbox so that logs catch up by themselves.
