"""Model calls through LangChain: prompt -> model -> validated Pydantic object."""
from langchain.chat_models import init_chat_model

from agent import config, prompts
from agent.schemas import GroundedAnswer, Reading


class Brain:
    """The only two things we ever ask a model to do: read a reply, and answer from context."""

    def __init__(self, model_name: str = config.LLM_MODEL):
        model = init_chat_model(model_name, temperature=0)
        self._read = prompts.UNDERSTAND | self._structured(model, Reading)
        self._answer = prompts.ANSWER | self._structured(model, GroundedAnswer)

    @staticmethod
    def _structured(model, schema):
        # json_schema makes the provider constrain its output to our schema.
        # Retries cover rate limits and network blips; after 3 the caller hands off to a human.
        return model.with_structured_output(schema, method="json_schema").with_retry(
            stop_after_attempt=3, wait_exponential_jitter=True)

    def read(self, **fields) -> Reading:
        return self._read.invoke(fields, config={"run_name": "understand_reply"})

    def answer(self, question: str, context: str) -> GroundedAnswer:
        return self._answer.invoke({"question": question, "context": context},
                                   config={"run_name": "grounded_answer"})
