"""The stored side of a run: beginning, saving each step, and ending it.

Each function is one transaction, so a crash leaves the run before or after it, never
in the middle.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Final
from uuid import UUID, uuid4

from resolvr.agent.prompts.system_prompt import PROMPT_VERSION
from resolvr.agent.tool import ToolResult
from resolvr.agent.transcript import news_entries, open_calls, results_entry
from resolvr.application.hand_over import Handover, hand_over
from resolvr.application.ports.conversations import Run, Step, TranscriptEntry
from resolvr.application.ports.unit_of_work import Actor, ActorKind, OpenUnitOfWork, UnitOfWork
from resolvr.application.send_message import queue_run
from resolvr.domain.conversation import (
    Author,
    Conversation,
    ConversationStatus,
    Reply,
    RunStatus,
    RunUse,
)

_WITH_AGENT: Final = ConversationStatus.WITH_AGENT

# Closes a call whose result was never stored, because a person took over in between.
_INTERRUPTED: Final = ToolResult(
    "A member of staff took over before this finished. It may or may not have taken effect: "
    "look the order up before you say anything about it.",
    "INTERRUPTED",
    is_error=True,
)

# A run that ended without an answer leaves the shop's note at the end, and the model
# accepts new messages after such a note only when an answer stands between them.
_NO_ANSWER: Final = TranscriptEntry(
    "assistant", [{"type": "text", "text": "(A member of staff continued from here.)"}]
)


@dataclass(frozen=True, slots=True)
class Progress:
    """What just happened: steps for the staff's view, and what the model must see again."""

    steps: tuple[Step, ...] = ()
    entry: TranscriptEntry | None = None


@dataclass(frozen=True, slots=True)
class ActiveRun:
    id: UUID
    sandbox_id: UUID
    conversation: Conversation


async def begin_run(
    open_work: OpenUnitOfWork, sandbox_id: UUID, run_id: UUID, model_name: str
) -> ActiveRun | None:
    """Starts a queued run or takes up an interrupted one. `None`: nothing to do."""
    async with open_work(sandbox_id) as work:
        run = await work.runs.find(run_id)
        if run is None or run.status not in (RunStatus.QUEUED, RunStatus.RUNNING):
            return None
        conversation = await work.conversations.lock(run.conversation_id)
        if conversation is None:
            return None
        if conversation.status is not _WITH_AGENT:
            await work.runs.finish(run_id, RunStatus.HANDED_OVER, "staff_took_over")
            return None
        if run.status is RunStatus.QUEUED:
            await _read_news(work, run, conversation)
            await work.runs.start(run_id, model_name, PROMPT_VERSION)
        return ActiveRun(run_id, sandbox_id, conversation)


async def _read_news(work: UnitOfWork, run: Run, conversation: Conversation) -> None:
    transcript = await work.transcripts.read(run.conversation_id)
    unread = await work.conversations.unread_by_agent(conversation)
    entries = news_entries(conversation, unread, await work.current_time())
    if calls := open_calls(transcript):
        entries.insert(0, results_entry([(call, _INTERRUPTED) for call in calls]))
    elif transcript and transcript[-1].role == "system":
        entries.insert(0, _NO_ANSWER)
    await work.transcripts.append(run.conversation_id, entries)
    if unread:
        await work.conversations.mark_read(run.conversation_id, unread[-1].sequence)


async def read_run(
    open_work: OpenUnitOfWork, run: ActiveRun
) -> tuple[list[TranscriptEntry], RunUse] | None:
    """`None` when a person took over: the run is then finished (BR-12)."""
    async with open_work(run.sandbox_id) as work:
        if await work.conversations.status(run.conversation.id) is not _WITH_AGENT:
            await work.runs.finish(run.id, RunStatus.HANDED_OVER, "staff_took_over")
            return None
        return await work.transcripts.read(run.conversation.id), await work.runs.use(run.id)


async def spent_today_usd(open_work: OpenUnitOfWork, run: ActiveRun) -> Decimal:
    async with open_work(run.sandbox_id) as work:
        return await work.runs.spent_today_usd()


async def save_progress(open_work: OpenUnitOfWork, run: ActiveRun, progress: Progress) -> None:
    async with open_work(run.sandbox_id) as work:
        await _save(work, run, progress)


async def finish_with_reply(
    open_work: OpenUnitOfWork, run: ActiveRun, progress: Progress, reply: Reply
) -> None:
    async with open_work(run.sandbox_id) as work:
        conversation = await work.conversations.lock(run.conversation.id)
        if conversation is None or conversation.status is not _WITH_AGENT:
            # BR-12: a person took over while the model was writing. The reply is dropped.
            await _save(work, run, Progress(progress.steps))
            await work.runs.finish(run.id, RunStatus.HANDED_OVER, "staff_took_over")
            return
        await _save(work, run, progress)
        await work.conversations.add_message(uuid4(), conversation.id, Author.AGENT, reply)
        await work.runs.finish(run.id, RunStatus.SUCCEEDED, "replied")
        unread = await work.conversations.unread_by_agent(conversation)
        if any(message.author is Author.CUSTOMER for message in unread):
            await queue_run(work, conversation.id)


async def finish_with_handover(
    open_work: OpenUnitOfWork, run: ActiveRun, progress: Progress, handover: Handover
) -> None:
    async with open_work(run.sandbox_id) as work:
        await _save(work, run, progress)
        conversation = await work.conversations.lock(run.conversation.id)
        if conversation is not None:
            await hand_over(work, conversation, handover, Actor(ActorKind.AGENT, "agent", run.id))
        await work.runs.finish(run.id, RunStatus.HANDED_OVER, handover.reason)


async def _save(work: UnitOfWork, run: ActiveRun, progress: Progress) -> None:
    for step in progress.steps:
        await work.runs.add_step(run.id, step)
    if progress.entry is not None:
        await work.transcripts.append(run.conversation.id, [progress.entry])
