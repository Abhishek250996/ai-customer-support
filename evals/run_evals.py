import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator, EvaluatorContext

from app.ai.decide import decide
from app.ai.schemas import Decision
from evals.golden_emails import GOLDEN_EMAILS


@dataclass
class SectionMatches(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> bool:
        return ctx.output.section == ctx.expected_output["section"]


@dataclass
class ActionMatches(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> bool:
        return ctx.output.action == ctx.expected_output["action"]


# The Gemini client gets tied to the first event loop that uses it, so every AI call
# must run on the same thread. Cases therefore run one at a time.
_ai_thread = ThreadPoolExecutor(max_workers=1)


def decide_with_retry(email: str, attempts: int = 4) -> Decision:
    """The Gemini free tier allows 15 requests a minute per model: wait and retry when it is hit."""
    for attempt in range(attempts):
        try:
            return decide(email)
        except Exception as error:
            busy = any(code in repr(error) for code in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE"))
            if not busy or attempt == attempts - 1:
                raise
            time.sleep(60)


async def run_pipeline(email: str) -> Decision:
    return await asyncio.get_running_loop().run_in_executor(_ai_thread, decide_with_retry, email)


dataset = Dataset(
    name="golden-emails",
    cases=[
        Case(
            name=case["name"],
            inputs=case["email"],
            expected_output={"section": case["section"], "action": case["action"]},
        )
        for case in GOLDEN_EMAILS
    ],
    evaluators=[SectionMatches(), ActionMatches()],
)

if __name__ == "__main__":
    report = dataset.evaluate_sync(run_pipeline, max_concurrency=4)
    report.print(include_input=False, include_output=True, include_durations=False)