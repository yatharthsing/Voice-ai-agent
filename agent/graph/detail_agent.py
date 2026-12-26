"""Agent 2: collects problem, landmark and time slot from free text in Hindi or English."""
from agent import config, guards
from agent.graph.calling_agent import MENU
from agent.graph.state import CallState, Tools

DAY_NAMES = {"tomorrow": "tomorrow", "day_after": "the day after tomorrow"}

# What the model is told we asked. The slots themselves are left out on purpose: small
# models copied the offered time into the answer even when the customer had not said it.
QUESTIONS = {"key": "Confirm, cancel or reschedule tomorrow's visit?",
             "problem": "What is the problem with the appliance?",
             "landmark": "Is there a landmark near your address?",
             "slot": "Which time suits you?"}


def human(reason: str, say: str, priority: str = "normal") -> dict:
    """The fields that send a call to a person."""
    return {"outcome": "human", "reason": reason, "say": say, "priority": priority}


class DetailAgent:
    def __init__(self, tools: Tools):
        self.tools = tools

    # ---- node: decide the next question ----
    def ask_next(self, state: CallState) -> dict:
        """Ask for the first thing that is still missing. If nothing is, the call is done."""
        lead = state["say"]                 # reply to the last thing the customer said
        details, visit = state["details"], state["visit"]

        if state["choice"] is None:
            return {"asking": "key", "say": f"{lead} {MENU}"}
        if state["choice"] == "reschedule" and not state["slot_agreed"]:
            return self._ask_for_slot(state, lead)
        if not details.get("problem"):
            return {"asking": "problem", "say": f"{lead} What is the problem with your {visit['appliance']}?"}
        if not details.get("landmark"):
            return {"asking": "landmark", "say": f"{lead} Is there a landmark near your address?"}
        if not state["slot_agreed"]:
            return {"asking": "slot", "say": f"{lead} Your visit is tomorrow, {visit['time_window']}. "
                                             "Does that still suit you, or would you prefer another time?"}
        if state["choice"] == "confirm":
            return {"outcome": "confirmed", "reason": "Customer confirmed the booked time",
                    "say": f"{lead} All set. The technician will come tomorrow, {visit['time_window']}."}
        return {"outcome": "rescheduled", "reason": f"Customer moved the visit to {self._booked(visit)}",
                "say": f"{lead} All set. See you then."}

    def _ask_for_slot(self, state: CallState, lead: str) -> dict:
        slots = self.tools.pg.open_slots(state["visit"]["appliance"])
        names = {str(date): day for day, date in self.tools.pg.days.items()}
        offers = []
        if state["current_ok"]:             # they never ruled out the time they already have
            offers.append({"day": "tomorrow", "window": state["visit"]["time_window"]})
        for slot in slots:
            offer = {"day": names[str(slot["slot_date"])], "window": slot["time_window"]}
            if offer not in offers:         # two technicians in one window is one offer
                offers.append(offer)
        if not offers:
            return human("Wants a new time but every suitable slot is full",
                         f"{lead} There is no free time right now. A colleague will contact you.")
        offers = offers[:4]
        return {"asking": "slot", "offers": offers,
                "say": f"{lead} We have {self._list(offers)}. Which one suits you?"}

    @staticmethod
    def _list(offers: list[dict]) -> str:
        return ", or ".join(f"{DAY_NAMES[o['day']]} {o['window']}" for o in offers)

    def _booked(self, visit: dict) -> str:
        day = next((d for d, date in self.tools.pg.days.items()
                    if str(date) == str(visit["slot_date"])), "")
        return f"{DAY_NAMES.get(day, visit['slot_date'])}, {visit['time_window']}"

    # ---- node: turn the reply into structured data and choose what happens ----
    def understand(self, state: CallState) -> dict:
        visit, reply = state["visit"], state["reply"]
        text = (reply.get("text") or "").strip()
        kind = reply["kind"] if reply["kind"] in ("no_answer", "hang_up") else "speech"
        self.tools.pg.save_response(visit["id"], state["attempt"], state["asking"], kind, text or None)

        # The line went dead after they had already chosen something.
        if kind != "speech":
            if state["choice"] == "confirm":
                return {"outcome": "confirmed", "say": "",
                        "reason": "Customer pressed 1, then the call dropped before all details were taken"}
            return human("Call dropped before a new time was agreed", "")

        # Rules first: they work even if the model is down.
        if guards.is_hazard(text):
            return self._hazard(state, text)
        if guards.is_do_not_call(text):
            return self._do_not_call(visit)
        try:
            reading = self.tools.brain.read(
                appliance=visit["appliance"], asked=QUESTIONS[state["asking"]], reply=text)
        except Exception as error:          # only the model call is inside this try
            return human(f"Language model failed ({type(error).__name__}), so a person must call back",
                         "Sorry, I am having a technical problem. A colleague will contact you.")
        if reading.safety_hazard:
            return self._hazard(state, reading.problem or text)
        if reading.intent == "do_not_call":
            return self._do_not_call(visit)
        if state["turns"] >= config.MAX_TURNS:
            return human("Call was too long without a clear result", "A colleague will contact you.")

        # Keep any detail they gave, even if it is not what we asked about.
        details = {**state["details"], "language": reading.language}
        for field in ("problem", "landmark"):
            # A question is not a fault report: "what will it cost?" must not become the problem.
            if getattr(reading, field) and reading.intent != "question":
                details[field] = getattr(reading, field)
        if is_only_appliance(details.get("problem"), visit["appliance"]):
            details.pop("problem")          # so that ask_next asks for the fault
        update = {"details": details, "say": "", "wanted": None, "question": None,
                  "unclear": 0}

        if reading.intent == "question" and reading.question_in_english:
            return {**update, "question": reading.question_in_english}
        if reading.intent == "cancel":
            return {**update, "outcome": "cancelled", "reason": "Customer cancelled by voice",
                    "say": "Your visit is cancelled, free of charge. Thank you for telling us."}
        if reading.intent in ("not_home", "reschedule"):
            # The latest statement wins over an earlier "press 1".
            update |= {"choice": "reschedule", "slot_agreed": False, "current_ok": False,
                       "say": "No problem, we will not come at that time."}
        return self._read_slot(state, reading, text, update)

    def _read_slot(self, state: CallState, reading, text: str, update: dict) -> dict:
        """Work out which slot they mean. Only a clear answer may be booked."""
        choice, asked = update.get("choice", state["choice"]), state["asking"]
        has_window = reading.window != "not_said"
        about_time = asked == "slot" or has_window or reading.intent in ("not_home", "reschedule")
        yes = asked == "slot" and guards.is_plain_yes(text)
        vague = about_time and not yes and (reading.slot_is_vague or guards.is_hedged(text))

        if reading.day == "later_date":
            return {**update, **human("Wants a day we cannot book yet",
                                      "I cannot book that day. A colleague will contact you.")}
        if has_window and not vague:
            # "10 to 12" without a day means the offer with that window, else tomorrow.
            offered = [o["day"] for o in state["offers"] if o["window"] == reading.window]
            day = reading.day if reading.day != "not_said" else (offered or ["tomorrow"])[0]
            wanted = {"day": day, "window": reading.window}
            if not (reading.intent == "not_home" and self._is_current(state["visit"], wanted)):
                return {**update, "wanted": wanted, "choice": choice or "reschedule"}
        if (yes or reading.intent == "agree") and not vague:
            if choice is None:
                return {**update, "choice": "confirm", "say": "Thank you, your visit is confirmed."}
            if state["asking"] == "slot" and choice == "confirm" and not state["offers"]:
                return {**update, "slot_agreed": True}
            if state["asking"] == "slot" and len(state["offers"]) == 1:
                return {**update, "wanted": state["offers"][0]}
        if reading.intent in ("not_home", "reschedule") and not vague:
            return update

        # Did the reply answer the question we asked?
        if asked in ("problem", "landmark") and details_given(update, state, asked) and not vague:
            return {**update, "say": "Thank you."}
        unclear = state["unclear"] + 1
        if unclear >= config.MAX_UNCLEAR:
            return {**update, "unclear": unclear,
                    **human(f"Reply still unclear after asking again: \"{text}\"",
                            "I want to get this right, so a colleague will contact you.")}
        if vague:                           # offer exact times instead of guessing one
            return {**update, "unclear": unclear, "choice": "reschedule", "slot_agreed": False,
                    "say": "I need an exact time."}
        return {**update, "unclear": unclear, "say": "Sorry, I did not get that."}

    def _is_current(self, visit: dict, wanted: dict) -> bool:
        return (str(self.tools.pg.days[wanted["day"]]) == str(visit["slot_date"])
                and wanted["window"] == visit["time_window"])

    @staticmethod
    def _hazard(state: CallState, problem: str) -> dict:
        details = {**state["details"], "problem": problem, "safety_hazard": True}
        return {"details": details, **human(
            f"Safety hazard reported: \"{problem}\"",
            "Please switch the appliance off, unplug it if it is safe, and do not use it. "
            "I am passing this to a colleague right now.", priority="urgent")}

    def _do_not_call(self, visit: dict) -> dict:
        self.tools.pg.set_do_not_call(visit["customer_id"])
        return human("Customer asked not to be called again; decide the visit without phoning",
                     "Understood. We will not call you again. Goodbye.")

    # ---- node: RAG ----
    def answer_question(self, state: CallState) -> dict:
        question = state["question"]
        try:
            result = self.tools.kb.answer(question)
        except Exception as error:
            result = {"found": False, "why": type(error).__name__}
        if result["found"]:
            return {"question": None, "say": result["answer"]}
        # The visit can still go ahead, so the call continues. A person answers the question.
        return {"question": None, "open_question": question,
                "say": "I do not have that information, so a colleague will get back to you on it."}

    # ---- node: take the slot in PostgreSQL ----
    def book_slot(self, state: CallState) -> dict:
        visit, wanted = state["visit"], state["wanted"]
        if self._is_current(visit, wanted):
            return {"slot_agreed": True, "choice": "confirm", "offers": [], "wanted": None,
                    "say": "Good, that is the time you already have."}
        if self.tools.pg.move_visit(visit["id"], visit["appliance"], wanted["day"], wanted["window"]):
            moved = plain(self.tools.pg.visit(visit["id"]))
            return {"visit": moved, "slot_agreed": True, "choice": "reschedule", "offers": [],
                    "wanted": None, "say": f"Done, your visit is now {self._booked(moved)}."}
        return {"wanted": None, "choice": "reschedule", "slot_agreed": False,
                "say": f"Sorry, {DAY_NAMES[wanted['day']]} {wanted['window']} is full."}

    # ---- node: save everything about the call ----
    def end_call(self, state: CallState) -> dict:
        visit, details = state["visit"], state["details"]
        transcript = state["transcript"]
        if state["say"]:
            transcript = transcript + [{"speaker": "agent", "text": state["say"].strip()}]
        extracted = {"customer": visit["name"], "appliance": visit["appliance"],
                     "problem": details.get("problem"), "landmark": details.get("landmark"),
                     "preferred_slot": self._booked(visit) if state["slot_agreed"] else None,
                     "safety_hazard": details.get("safety_hazard", False),
                     "language": details.get("language"), "open_question": state["open_question"]}
        self.tools.pg.save_details(visit["id"], details.get("problem"), details.get("landmark"))
        self.tools.mongo.save_call(state["run_id"], visit["id"], transcript, extracted, state["outcome"])
        if state["outcome"] == "human":     # logged now, so an urgent case never waits for the last call
            self.tools.mongo.log_decision(
                state["run_id"], visit["id"], "call", customer=visit["name"], needs_human=True,
                priority=state["priority"], reason=state["reason"])
        return {"transcript": transcript, "say": state["say"].strip()}


def is_only_appliance(problem: str | None, appliance: str) -> bool:
    """"washing machine" names the appliance; it does not say what is wrong with it."""
    words = set((problem or "").lower().replace(".", "").split())
    return bool(words) and words <= set(appliance.lower().split()) | {"my", "the", "repair", "machine"}


def details_given(update: dict, state: CallState, field: str) -> bool:
    """Did this reply fill a field that was still empty?"""
    return bool(update["details"].get(field)) and not state["details"].get(field)


def plain(row: dict) -> dict:
    """Dates become text so the state can be saved as JSON."""
    return {k: str(v) if k == "slot_date" and v else v for k, v in row.items()}


def after_ask(state: CallState) -> str:
    if state["outcome"]:
        return "end_call"
    return "wait_for_key" if state["asking"] == "key" else "wait_for_reply"


def after_understand(state: CallState) -> str:
    if state["outcome"]:
        return "end_call"
    if state["question"]:
        return "answer_question"
    return "book_slot" if state["wanted"] else "ask_next"
