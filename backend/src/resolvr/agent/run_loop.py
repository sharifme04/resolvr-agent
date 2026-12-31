"""One run of the agent: from a customer's message to a reply or a handover.

After every step the state is stored, and each step is chosen from the stored state
alone. A run that was interrupted anywhere therefore continues by running this again.
"""

import asyncio
import time
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from resolvr.agent.prompts.system_prompt import SYSTEM_PROMPT
from resolvr.agent.run_state import (
    ActiveRun,
    Progress,
    begin_run,
    finish_with_handover,
    finish_with_reply,
    read_run,
    save_progress,
    spent_today_usd,
)
from resolvr.agent.tool import ToolResult
from resolvr.agent.tool_box import MILLISECONDS, ToolBox
from resolvr.agent.transcript import open_calls, reply_from, results_entry
from resolvr.application.hand_over import Handover
from resolvr.application.ports.conversations import Block, Step, StepKind, TranscriptEntry
from resolvr.application.ports.language_model import (
    LanguageModel,
    ModelAnswer,
    ModelTask,
    ModelUnavailableError,
    StopReason,
)
from resolvr.application.ports.live_updates import LiveUpdates
from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.domain.conversation import HandoverReason, RunUse

LIMIT_REACHED = Handover(
    HandoverReason.RUN_LIMIT, "The agent reached its limit before it could finish."
)
DAILY_LIMIT_REACHED = Handover(HandoverReason.DAILY_LIMIT, "Today's AI budget is used up.")
MODEL_UNAVAILABLE = Handover(HandoverReason.MODEL_UNAVAILABLE, "The model could not be reached.")
MODEL_REFUSED = Handover(HandoverReason.MODEL_REFUSED, "The language model declined to answer.")
INTERNAL_ERROR = Handover(HandoverReason.INTERNAL_ERROR, "The agent failed several times in a row.")


@dataclass(frozen=True, slots=True)
class AgentRunner:
    open_work: OpenUnitOfWork
    model: LanguageModel
    tools: ToolBox
    live: LiveUpdates
    daily_cap_usd: Decimal

    async def run(self, sandbox_id: UUID, run_id: UUID) -> None:
        run = await begin_run(self.open_work, sandbox_id, run_id, self.model.name)
        if run is None:
            return
        while await self._take_step(run):
            pass

    async def give_up(self, sandbox_id: UUID, run_id: UUID) -> None:
        """For a run that keeps failing: a person takes over instead."""
        run = await begin_run(self.open_work, sandbox_id, run_id, self.model.name)
        if run is not None:
            await finish_with_handover(self.open_work, run, Progress(), INTERNAL_ERROR)

    async def _take_step(self, run: ActiveRun) -> bool:
        """Does the next thing. Tells whether there is more to do."""
        stored = await read_run(self.open_work, run)
        if stored is None:
            return False
        transcript, use = stored
        if calls := open_calls(transcript):
            return await self._run_tools(run, calls)
        if limit := await self._reached_limit(run, use):
            return await self._hand_over(run, limit)
        started = time.monotonic()
        try:
            answer = await self._ask_model(run, transcript, use)
        except TimeoutError:
            return await self._hand_over(run, LIMIT_REACHED)
        except ModelUnavailableError:
            return await self._hand_over(run, MODEL_UNAVAILABLE)
        duration = round((time.monotonic() - started) * MILLISECONDS)
        return await self._use_answer(run, transcript, answer, duration)

    async def _reached_limit(self, run: ActiveRun, use: RunUse) -> Handover | None:
        if use.is_exhausted:
            return LIMIT_REACHED
        is_spent = await spent_today_usd(self.open_work, run) >= self.daily_cap_usd
        return DAILY_LIMIT_REACHED if is_spent else None

    async def _ask_model(
        self, run: ActiveRun, transcript: list[TranscriptEntry], use: RunUse
    ) -> ModelAnswer:
        await self.live.model_started(run.conversation.id)

        async def hear_text(text: str) -> None:
            await self.live.text_written(run.conversation.id, text)

        task = ModelTask(SYSTEM_PROMPT, self.tools.definitions, transcript)
        async with asyncio.timeout(use.remaining_time.total_seconds()):
            return await self.model.answer(task, hear_text)

    async def _use_answer(
        self,
        run: ActiveRun,
        transcript: list[TranscriptEntry],
        answer: ModelAnswer,
        duration_ms: int,
    ) -> bool:
        entry = TranscriptEntry("assistant", answer.content)
        if answer.stop_reason is StopReason.REFUSED:
            step = _model_step(answer, "refused", duration_ms)
            return await self._hand_over(run, MODEL_REFUSED, Progress((step,)))
        if answer.stop_reason is StopReason.TOOL_USE and open_calls([entry]):
            # Stored before any tool runs, so that a crash cannot lose what was asked.
            step = _model_step(answer, "tool_use", duration_ms)
            await save_progress(self.open_work, run, Progress((step,), entry))
            return True
        reply = reply_from(answer.content, transcript)
        if answer.stop_reason is not StopReason.DONE or reply is None:
            step = _model_step(answer, "discarded", duration_ms)
            await save_progress(self.open_work, run, Progress((step,)))
            return True
        step = _model_step(answer, "replied", duration_ms)
        await finish_with_reply(self.open_work, run, Progress((step,), entry), reply)
        return False

    async def _run_tools(self, run: ActiveRun, calls: list[Block]) -> bool:
        results: list[tuple[Block, ToolResult]] = []
        steps: list[Step] = []
        for call in calls:
            await self.live.tool_started(run.conversation.id, call["name"])
            result, step = await self.tools.run(call, run.sandbox_id, run.conversation, run.id)
            results.append((call, result))
            steps.append(step)
        handover = next((result.handover for _, result in results if result.handover), None)
        progress = Progress(tuple(steps), results_entry(results))
        if handover:
            return await self._hand_over(run, handover, progress)
        await save_progress(self.open_work, run, progress)
        return True

    async def _hand_over(
        self, run: ActiveRun, handover: Handover, progress: Progress | None = None
    ) -> bool:
        await finish_with_handover(self.open_work, run, progress or Progress(), handover)
        return False


def _model_step(answer: ModelAnswer, outcome: str, duration_ms: int) -> Step:
    return Step(
        StepKind.MODEL,
        outcome,
        duration_ms,
        input_tokens=answer.input_tokens,
        cached_tokens=answer.cached_tokens,
        output_tokens=answer.output_tokens,
        cost_usd=answer.cost_usd,
    )
