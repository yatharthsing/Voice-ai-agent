"""Connects the three agents. Read this file first: it is the map of the project."""
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from agent.graph.calling_agent import CallingAgent, after_dial, after_key, wait_for_customer
from agent.graph.decision_agent import DecisionAgent, after_decide
from agent.graph.detail_agent import DetailAgent, after_ask, after_understand, plain
from agent.graph.state import CallState, CampaignState, Tools


def build_call_graph(tools: Tools, checkpointer=None):
    """One phone call: calling agent, then detail agent."""
    calling, detail = CallingAgent(tools), DetailAgent(tools)
    g = StateGraph(CallState)

    g.add_node("dial", calling.dial)
    g.add_node("wait_for_key", wait_for_customer)
    g.add_node("handle_key", calling.handle_key)
    g.add_node("ask_next", detail.ask_next)
    g.add_node("wait_for_reply", wait_for_customer)
    g.add_node("understand", detail.understand)
    g.add_node("answer_question", detail.answer_question)
    g.add_node("book_slot", detail.book_slot)
    # Safe to repeat: it only sets values and upserts, so a database blip is simply retried.
    g.add_node("end_call", detail.end_call, retry_policy=RetryPolicy(max_attempts=3, retry_on=Exception))

    g.add_edge(START, "dial")
    g.add_conditional_edges("dial", after_dial, ["wait_for_key", "end_call"])
    g.add_edge("wait_for_key", "handle_key")
    g.add_conditional_edges("handle_key", after_key, ["wait_for_key", "understand", "ask_next", "end_call"])
    g.add_conditional_edges("ask_next", after_ask, ["wait_for_key", "wait_for_reply", "end_call"])
    g.add_edge("wait_for_reply", "understand")
    g.add_conditional_edges("understand", after_understand,
                            ["answer_question", "book_slot", "ask_next", "end_call"])
    g.add_edge("answer_question", "ask_next")
    g.add_edge("book_slot", "ask_next")
    g.add_edge("end_call", END)
    return g.compile(checkpointer=checkpointer)


def build_campaign_graph(tools: Tools, checkpointer=None):
    """The whole day: call everyone, decide, ask a human, fill gaps, publish."""
    call_graph = build_call_graph(tools)
    decision = DecisionAgent(tools)

    def load_visits(state: CampaignState) -> dict:
        return {"to_call": tools.pg.visits_to_call(), "results": []}

    def run_call(state: CampaignState) -> dict:
        # When the customer replies, LangGraph runs this function again from the top and the
        # call graph continues where it paused. So nothing here may write before the invoke.
        visit_id = state["to_call"][0]
        call = call_graph.invoke({"run_id": state["run_id"], "visit": plain(tools.pg.visit(visit_id))})
        result = {"visit_id": visit_id, "customer": call["visit"]["name"], "last_words": call["say"],
                  **{k: call[k] for k in ("outcome", "reason", "priority", "open_question")}}
        return {"to_call": state["to_call"][1:], "results": state["results"] + [result]}

    g = StateGraph(CampaignState)
    g.add_node("load_visits", load_visits)
    g.add_node("run_call", run_call)
    g.add_node("decide_visits", decision.decide_visits)
    g.add_node("human_review", decision.human_review)
    g.add_node("apply_review", decision.apply_review)
    g.add_node("fill_from_waiting_list", decision.fill_from_waiting_list)
    g.add_node("publish_schedule", decision.publish_schedule)

    def more_calls(state: CampaignState) -> str:
        return "run_call" if state["to_call"] else "decide_visits"

    g.add_edge(START, "load_visits")
    g.add_conditional_edges("load_visits", more_calls, ["run_call", "decide_visits"])
    g.add_conditional_edges("run_call", more_calls, ["run_call", "decide_visits"])
    g.add_conditional_edges("decide_visits", after_decide, ["human_review", "fill_from_waiting_list"])
    g.add_edge("human_review", "apply_review")
    g.add_edge("apply_review", "fill_from_waiting_list")
    g.add_edge("fill_from_waiting_list", "publish_schedule")
    g.add_edge("publish_schedule", END)
    return g.compile(checkpointer=checkpointer)
