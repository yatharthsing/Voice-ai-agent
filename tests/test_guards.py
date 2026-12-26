import pytest

from agent import guards


@pytest.mark.parametrize("text", [
    "There is a burning smell", "jalne ki smell aa rahi hai", "जलने की बदबू आ रही है",
    "I saw sparks", "jalne ki badboo aa rahi hai", "shock lagta hai", "aag lag gayi", "I got a shock", "dhuan nikal raha hai", "machine mein current lag raha hai"])
def test_hazards(text):
    assert guards.is_hazard(text)


@pytest.mark.parametrize("text", ["AC gas refill karna hai", "Not cooling", "paani tapak raha hai"])
def test_not_hazards(text):
    assert not guards.is_hazard(text)


@pytest.mark.parametrize("text", [
    "Do not call me again", "Do not call me again please", "don't call me", "Stop calling me!", "mujhe call mat karo", "मुझे कॉल मत करो"])
def test_do_not_call(text):
    assert guards.is_do_not_call(text)


@pytest.mark.parametrize("text", ["Don't call before 10 am", "Please call me later"])
def test_still_allowed_to_call(text):
    assert not guards.is_do_not_call(text)


def test_negated_hazard_is_a_known_false_alarm():
    # On purpose: a needless human check is cheaper than a missed fire.
    assert guards.is_hazard("There is no burning smell")


@pytest.mark.parametrize("text", ["Yes", "Haan theek hai", "हाँ ठीक है", "Yes, that works"])
def test_plain_yes(text):
    assert guards.is_plain_yes(text)


@pytest.mark.parametrize("text", ["Yes but after 4", "ok maybe", "haan lekin kal nahi", "Harish Nagar"])
def test_not_a_plain_yes(text):
    assert not guards.is_plain_yes(text)
