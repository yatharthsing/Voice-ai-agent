"""Command line for the demo. Run `python -m agent.cli --help`."""
import argparse
import os
from datetime import datetime
from pathlib import Path

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from langsmith import Client, get_current_run_tree, traceable
from rich.console import Console
from rich.table import Table

from agent import config
from agent.db.mongo import Mongo
from agent.db.postgres import Postgres
from agent.graph.build import build_call_graph, build_campaign_graph, plain
from agent.graph.state import Tools
from agent.knowledge import KnowledgeBase
from agent.llm import Brain
from agent.runner import ScriptedCustomer, as_reply, load_json, run_until_human

console = Console()
RESULTS = Path(__file__).parent.parent / "results"


def make_tools(fresh: bool, model: str = config.LLM_MODEL) -> Tools:
    pg, mongo = Postgres(config.tomorrow() if fresh else None), Mongo()
    if fresh:
        pg.reset()
    brain = Brain(model)
    return Tools(pg, mongo, brain, KnowledgeBase(brain))


def new_run_id(name: str) -> str:
    return f"{name}-{datetime.now():%Y%m%d-%H%M%S}"


def show_turn(pause: dict, reply: dict):
    console.print(f"[cyan]Agent:[/] {pause['say'].strip()}")
    console.print(f"[yellow]{pause['customer']}:[/] {reply['text'] or '(' + reply['kind'] + ')'}")


@traceable(name="phone_call")
def run_one_call(tools: Tools, visit_id: int, run_id: str, get_reply, on_turn=show_turn,
                 fail_on_model_error=False) -> dict:
    """One call in one LangSmith trace, even though the graph pauses at every reply."""
    with PostgresSaver.from_conn_string(config.POSTGRES_URL) as checkpointer:
        checkpointer.setup()
        graph = build_call_graph(tools, checkpointer)
        state = run_until_human(
            graph, {"run_id": run_id, "visit": plain(tools.pg.visit(visit_id))},
            {"configurable": {"thread_id": f"{run_id}:{visit_id}"}, "recursion_limit": 100},
            get_reply, on_turn)
    if fail_on_model_error and state["reason"].startswith("Language model failed"):
        # The customer was still handed to a person, but the run must show as failed.
        raise RuntimeError(state["reason"])
    return state


# ---- commands ----
def chat(args):
    """You play the customer."""
    tools = make_tools(fresh=True)

    def ask(pause):
        console.print(f"[cyan]Agent:[/] {pause['say'].strip()}")
        text = console.input("[yellow]You:[/] ").strip()
        return as_reply(text or "<no_answer>", pause["asking"])

    console.print("Type a key or a sentence. Empty line = no answer. <hang_up> = hang up.\n")
    show_result(run_one_call(tools, args.visit, new_run_id("chat"), ask, on_turn=None))


def show_result(state: dict):
    if state["say"]:
        console.print(f"[cyan]Agent:[/] {state['say']}")
    console.print(f"[bold]Outcome:[/] {state['outcome']} ({state['reason']})\n")


def cases(args):
    """Run the 8 test cases with the real model and write results/test_cases.md."""
    lines = ["# Results for the 8 test cases", "",
             f"Real run on {datetime.now():%Y-%m-%d %H:%M} with model `{config.LLM_MODEL}`. "
             "Written by `python -m agent.cli cases`. Customer replies are scripted; "
             "everything the agent says and decides is live.", ""]
    summary, details = ["| Case | Customer behaviour | Outcome | Reason | Check |", "|---|---|---|---|---|"], []
    tools = make_tools(fresh=True)
    for case in load_json("test_cases.json"):
        console.rule(f"Case {case['case']}: {case['title']}")
        tools.pg.reset()
        state = run_one_call(tools, case["visit_id"], new_run_id(f"case{case['case']}"),
                             ScriptedCustomer(case["script"]))
        show_result(state)
        problems = check(case["expect"], state, tools, case["visit_id"])
        verdict = "PASS" if not problems else "FAIL: " + "; ".join(problems)
        console.print(verdict)
        summary.append(f"| {case['case']} | {case['title']} | {state['outcome']} | {state['reason']} | {verdict} |")
        details += [f"## Case {case['case']}: {case['title']}", ""]
        details += [f"- **{t['speaker'].title()}:** {t['text'].strip()}" for t in state["transcript"]]
        details += ["", f"Saved responses: `{responses(tools, case['visit_id'])}`  ",
                    f"Extracted: `{ {k: v for k, v in state['details'].items() if v} }`  ",
                    f"Outcome: **{state['outcome']}**, priority {state['priority']}. {state['reason']}.", ""]
        if state["open_question"]:
            details += [f"Passed to a human: \"{state['open_question']}\"", ""]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "test_cases.md").write_text("\n".join(lines + summary + [""] + details))


def responses(tools: Tools, visit_id: int) -> list[str]:
    return [r["response_type"] for r in tools.pg.responses(visit_id)]


def check(expect: dict, state: dict, tools: Tools, visit_id: int) -> list[str]:
    """Compare a finished call with what the case expects. Empty list = pass."""
    said = " ".join(t["text"] for t in state["transcript"] if t["speaker"] == "agent")
    problems = []
    for field in ("outcome", "priority"):
        if field in expect and state[field] != expect[field]:
            problems.append(f"{field} is {state[field]}, expected {expect[field]}")
    if "responses" in expect and responses(tools, visit_id)[:len(expect["responses"])] != expect["responses"]:
        problems.append("saved responses differ")
    if expect.get("agent_says", "") not in said:
        problems.append(f"agent never said '{expect['agent_says']}'")
    for field, word in expect.get("details", {}).items():
        if word.lower() not in (state["details"].get(field) or "").lower():
            problems.append(f"{field} is {state['details'].get(field)!r}, expected something with '{word}'")
    if expect.get("open_question") and not state["open_question"]:
        problems.append("question was not passed to a human")
    if expect.get("do_not_call") and not tools.pg.visit(visit_id)["do_not_call"]:
        problems.append("opt-out was not saved")
    return problems


def campaign(args):
    """Call all 10 customers, then stop and wait for the human review."""
    tools = make_tools(fresh=True)
    scripts = load_json("campaign_script.json")
    customers = {int(v): ScriptedCustomer(s) for v, s in scripts.items()}
    run_id, current = new_run_id("campaign"), None

    def on_turn(pause, reply):
        nonlocal current
        if pause["visit_id"] != current:
            current = pause["visit_id"]
            console.rule(f"Visit {current}: {pause['customer']}")
        show_turn(pause, reply)

    state = drive_campaign(tools, run_id, {"run_id": run_id}, lambda p: customers[p["visit_id"]](p), on_turn)
    table = Table("Visit", "Customer", "Outcome", "Reason", title="Call results")
    for r in state["results"]:
        table.add_row(str(r["visit_id"]), r["customer"], r["outcome"], r["reason"])
    console.print(table)
    if "__interrupt__" in state:
        show_human_cases(tools, run_id)
        console.print("The graph is paused. Answer with, for example:\n"
                      "  python -m agent.cli review 4=release 6=keep")
    else:
        show_schedule(tools)


@traceable(name="campaign")
def drive_campaign(tools, run_id, first_input, get_reply=None, on_turn=None) -> dict:
    with PostgresSaver.from_conn_string(config.POSTGRES_URL) as checkpointer:
        checkpointer.setup()
        graph = build_campaign_graph(tools, checkpointer)
        return run_until_human(graph, first_input,
                               {"configurable": {"thread_id": run_id}, "recursion_limit": 200},
                               get_reply, on_turn)


def review(args):
    """Resume the paused campaign, possibly hours later and in a new process."""
    answers = {}
    for item in args.answers:
        visit_id, _, answer = item.partition("=")
        if not visit_id.isdigit() or answer not in ("keep", "release"):
            raise SystemExit(f"'{item}' is not valid. Use <visit>=keep or <visit>=release.")
        answers[visit_id] = answer
    tools = make_tools(fresh=False)
    run_id = tools.mongo.latest_run()
    if not run_id or not run_id.startswith("campaign"):
        raise SystemExit("No paused campaign. Run `python -m agent.cli campaign` first.")
    drive_campaign(tools, run_id, Command(resume=answers))
    show_schedule(tools)


def show_schedule(tools: Tools):
    table = Table("Technician", "Window", "Customer", "Appliance", "Status", "Reason",
                  title=f"Schedule for {tools.pg.days['tomorrow']}", show_lines=True)
    for r in tools.pg.schedule():
        table.add_row(r["technician"], r["time_window"], r["customer"] or "(free)",
                      r["appliance"] or "", r["status"] or "", r["reason"] or "")
    console.print(table)


def show_human_cases(tools: Tools, run_id: str):
    table = Table("Visit", "Customer", "Priority", "Reason", title="Cases sent to a human", show_lines=True)
    for c in tools.mongo.human_cases(run_id):
        table.add_row(str(c["visit_id"]), c["customer"], c["priority"], c["reason"])
    console.print(table)


def show(args):
    """The database views the brief asks for."""
    tools = Tools(Postgres(), Mongo(), None, None)
    run_id = tools.mongo.latest_run()
    show_schedule(tools)
    show_human_cases(tools, run_id)
    console.print("One saved MongoDB transcript:")
    console.print(tools.mongo.db.transcripts.find_one({"run_id": run_id}))


def traces(args):
    """Make one successful and one failed LangSmith trace."""
    if os.getenv("LANGSMITH_TRACING", "").lower() != "true":
        raise SystemExit("Set LANGSMITH_TRACING=true and LANGSMITH_API_KEY in .env first.")
    good = load_json("test_cases.json")[4]      # case 5: full slot, then a new one
    provider = config.LLM_MODEL.split(":")[0]
    links = {}

    @traceable(name="shramii_demo")
    def traced(label, tools):
        links[label] = get_current_run_tree()
        return run_one_call(tools, good["visit_id"], new_run_id(label), ScriptedCustomer(good["script"]),
                            fail_on_model_error=True)

    traced("success", make_tools(fresh=True))
    try:                                        # a model that does not exist: a real outage
        traced("failure", make_tools(fresh=True, model=f"{provider}:model-that-does-not-exist"))
    except RuntimeError as error:
        console.print(f"[red]Failed as intended:[/] {error}")

    client = Client()
    client.flush()
    for label, run in links.items():
        url = client.share_run(run.id) if args.share else run.get_url()
        console.print(f"{label}: {url}")


def main():
    parser = argparse.ArgumentParser(description="Shramii voice agent")
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("chat", help="play the customer yourself")
    p.add_argument("--visit", type=int, default=1, choices=range(1, 11))
    p.set_defaults(run=chat)
    commands.add_parser("cases", help="run the 8 test cases").set_defaults(run=cases)
    commands.add_parser("campaign", help="call all 10 customers").set_defaults(run=campaign)
    p = commands.add_parser("review", help="answer the human cases and publish the schedule")
    p.add_argument("answers", nargs="*", help="<visit>=keep or <visit>=release")
    p.set_defaults(run=review)
    commands.add_parser("show", help="show schedule, human cases, one transcript").set_defaults(run=show)
    p = commands.add_parser("traces", help="one good and one failed LangSmith trace")
    p.add_argument("--share", action="store_true", help="create public links")
    p.set_defaults(run=traces)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
