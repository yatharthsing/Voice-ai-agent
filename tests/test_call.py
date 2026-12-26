"""One phone call at a time, including the 8 cases from the brief."""
import psycopg

from tests.conftest import reading

YES = reading("agree")
DETAILS = {"broken": reading(problem="Not working"), "mall": reading(landmark="City Mall"), "yes": YES}
HAPPY = {"key": ["1"], "problem": ["broken"], "landmark": ["mall"], "slot": ["yes"]}


def responses(pg, visit_id):
    with psycopg.connect(pg.url) as db:
        return [r[0] for r in db.execute(
            "SELECT response_type FROM call_responses WHERE visit_id=%s ORDER BY id", [visit_id])]


def said(state):
    return " ".join(t["text"] for t in state["transcript"] if t["speaker"] == "agent")


def test_confirm_collects_all_details(call, mongo):
    state = call(1, HAPPY, DETAILS)
    assert state["outcome"] == "confirmed"
    saved = mongo.db.extractions.find_one({"visit_id": 1})
    assert (saved["problem"], saved["landmark"]) == ("Not working", "City Mall")


def test_case1_wrong_key_is_saved_and_asked_again(call, pg):
    state = call(1, {**HAPPY, "key": ["7", "1"]}, DETAILS)
    assert state["outcome"] == "confirmed"
    assert "7 is not an option" in said(state)
    assert responses(pg, 1)[:2] == ["wrong_key", "confirm"]


def test_three_wrong_keys_go_to_a_human(call):
    assert call(1, {"key": ["7", "8", "9"]})["outcome"] == "human"


def test_case2_no_answer_is_retried_then_unreachable(call, pg):
    assert call(1, {"key": []})["outcome"] == "unreachable"
    assert responses(pg, 1) == ["no_answer", "no_answer"]


def test_case3_not_home_overrides_the_confirmation(call, pg):
    state = call(1, {"key": ["1"], "problem": ["not home", "broken"], "slot": ["day after 2pm"],
                     "landmark": ["mall"]},
                 {**DETAILS, "not home": reading("not_home"),
                  "day after 2pm": reading(day="day_after", window="14:00-16:00")})
    assert state["outcome"] == "rescheduled"
    assert pg.visit(1)["slot_date"] == pg.days["day_after"]


def test_case4_vague_time_is_asked_once_then_human(call, pg):
    vague = "Come sometime after lunch, maybe"
    # Even if the model wrongly picks an exact window, "maybe" must not be booked.
    state = call(1, {"key": ["3"], "slot": [vague, vague]},
                 {vague: reading(window="14:00-16:00", day="tomorrow")})
    assert state["outcome"] == "human"
    assert "exact time" in said(state)
    assert pg.visit(1)["slot_id"] == 1      # nothing moved


def test_case5_full_slot_offers_others(call, pg):
    state = call(1, {"key": ["3"], "slot": ["tomorrow 2pm", "day after 10am"],
                     "problem": ["broken"], "landmark": ["mall"]},
                 {**DETAILS, "tomorrow 2pm": reading(day="tomorrow", window="14:00-16:00"),
                  "day after 10am": reading(day="day_after", window="10:00-12:00")})
    assert "tomorrow 14:00-16:00 is full" in said(state)
    assert state["outcome"] == "rescheduled"


def test_reschedule_with_nothing_free_goes_to_a_human(call, pg):
    with psycopg.connect(pg.url) as db:
        db.execute("DELETE FROM technician_slots WHERE slot_date = %s", [pg.days["day_after"]])
    state = call(1, {"key": ["3"]})
    assert state["outcome"] == "human" and "every suitable slot is full" in state["reason"]
    assert pg.visit(1)["slot_id"] == 1      # keeps the old slot meanwhile


def test_case6_burning_smell_is_urgent_without_the_model(call, mongo):
    state = call(1, {"key": ["1"], "problem": ["jalne ki smell aa rahi hai"]})   # no reading needed
    assert (state["outcome"], state["priority"]) == ("human", "urgent")
    assert "switch the appliance off" in said(state)
    assert mongo.db.decision_logs.find_one({"visit_id": 1})["priority"] == "urgent"


def test_case7_unknown_price_goes_to_human_but_visit_is_confirmed(call):
    state = call(1, {**HAPPY, "problem": ["cost?", "broken"]},
                 {**DETAILS, "cost?": reading("question", question_in_english="repair cost")})
    assert state["outcome"] == "confirmed" and state["open_question"] == "repair cost"
    assert "do not have that information" in said(state)


def test_known_question_is_answered(call):
    state = call(1, {**HAPPY, "problem": ["w?", "broken"]},
                 {**DETAILS, "w?": reading("question", question_in_english="warranty?")})
    assert state["open_question"] is None and "30 days" in said(state)


def test_case8_do_not_call_is_saved_and_respected(call, pg):
    assert call(1, {"key": ["Do not call me again"]})["outcome"] == "human"
    assert pg.visit(1)["do_not_call"] is True
    again = call(1, HAPPY, DETAILS)         # a later campaign must not ring them
    assert again["transcript"] == [] and "opted out" in again["reason"]


def test_model_failure_goes_to_a_human(call):
    state = call(1, {"key": ["1"], "problem": ["broken"]}, {"broken": TimeoutError()})
    assert state["outcome"] == "human" and "TimeoutError" in state["reason"]


def test_hedge_words_in_a_problem_are_not_about_time(call):
    text = "maybe the motor is broken"
    state = call(1, {**HAPPY, "problem": [text]}, {**DETAILS, text: reading(problem="Motor may be broken")})
    assert state["outcome"] == "confirmed"


def test_vague_reply_can_still_keep_the_current_slot(call):
    state = call(1, {**HAPPY, "slot": ["later maybe", "ok 10 to 12"]},
                 {**DETAILS, "later maybe": reading(slot_is_vague=True),
                  "ok 10 to 12": reading(window="10:00-12:00")})
    assert state["outcome"] == "confirmed"


def test_short_mongodb_failure_is_retried_without_duplicates(call, mongo, monkeypatch):
    save, failures = mongo.save_call, [ConnectionError("mongo down")]

    def flaky(*args):
        if failures:
            raise failures.pop()
        save(*args)

    monkeypatch.setattr(mongo, "save_call", flaky)
    assert call(1, HAPPY, DETAILS)["outcome"] == "confirmed"
    assert mongo.db.transcripts.count_documents({"visit_id": 1}) == 1


def test_yes_confirms_even_if_the_model_calls_it_vague(call):
    # Seen in a real run with a small model.
    state = call(1, HAPPY, {**DETAILS, "yes": reading("agree", slot_is_vague=True)})
    assert state["outcome"] == "confirmed"


def test_a_question_is_not_stored_as_the_problem(call, mongo):
    # Also seen in a real run: the model filled "problem" from a question about cost.
    call(1, {**HAPPY, "problem": ["cost?", "broken"]},
         {**DETAILS, "cost?": reading("question", problem="Repair cost", question_in_english="repair cost")})
    assert mongo.db.extractions.find_one({"visit_id": 1})["problem"] == "Not working"


def test_appliance_name_is_not_a_problem(call, mongo):
    # Seen in a real run of case 5: "washing machine" was saved as the fault.
    call(5, {"key": ["3"], "slot": ["day after 10am"], "problem": ["broken"], "landmark": ["mall"]},
         {**DETAILS, "day after 10am": reading(problem="Washing machine", day="day_after", window="10:00-12:00")})
    assert mongo.db.extractions.find_one({"visit_id": 5})["problem"] == "Not working"
