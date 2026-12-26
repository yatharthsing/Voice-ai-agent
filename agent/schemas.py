"""The structured JSON the model must return. Pydantic checks every reply."""
from typing import Literal

from pydantic import BaseModel, Field

Window = Literal["10:00-12:00", "12:00-14:00", "14:00-16:00", "16:00-18:00"]


class Reading(BaseModel):
    """What one customer reply means.

    Day and window use an explicit "not_said" instead of null: in our trials a small model
    filled in a made-up day when null was the only way to say "nothing".
    """

    intent: Literal[
        "give_details", "agree", "not_home", "cancel", "reschedule",
        "question", "do_not_call", "unclear",
    ] = Field(description="The main thing the customer wants with this reply")
    problem: str | None = Field(description="Appliance fault, in short plain English")
    landmark: str | None = Field(description="Landmark near the address, in Latin script")
    day: Literal["not_said", "tomorrow", "day_after", "later_date"] = Field(
        description="Day the customer WANTS. not_said if they did not name a day")
    window: Window | Literal["not_said"] = Field(
        description="Time window the customer WANTS. not_said if missing or not specific")
    slot_is_vague: bool = Field(
        description="True if they talk about timing but it does not fit one window")
    safety_hazard: bool = Field(
        description="True for burning smell, smoke, sparks, fire, electric shock or gas leak")
    question_in_english: str | None = Field(
        description="The customer's question translated to English, or null")
    language: Literal["english", "hindi", "hinglish"]


class GroundedAnswer(BaseModel):
    """An answer that may use only the retrieved FAQ and price list text."""

    answerable: bool = Field(description="True only if the context directly answers the question")
    answer: str | None = Field(description="One or two short sentences, or null if not answerable")
