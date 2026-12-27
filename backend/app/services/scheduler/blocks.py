"""Turning free slots into study blocks, and filling a block with topic sessions."""

from dataclasses import dataclass
from datetime import date
from math import ceil

from app.services.scheduler.types import PlannedSession, Slot, TopicInput, from_min, to_min

BLOCK_MAX = 60      # longest single study block (minutes)
MIN_BLOCK = 20      # shorter free gaps aren't worth a session
MIN_FRAGMENT = 10   # don't start a new topic fragment in less than this


@dataclass(frozen=True)
class Block:
    date: date
    start: int   # minute of day
    end: int

    @property
    def minutes(self) -> int:
        return self.end - self.start


def chop_slots(slots: list[Slot]) -> list[Block]:
    """Split each slot into roughly equal blocks of at most BLOCK_MAX minutes.

    70 free minutes -> 35 + 35 (not 60 + 10), so there's no useless leftover.
    """
    blocks: list[Block] = []
    for slot in sorted(slots, key=lambda s: (s.date, s.start)):
        s, e = to_min(slot.start), to_min(slot.end)
        length = e - s
        if length < MIN_BLOCK:
            continue
        n = ceil(length / BLOCK_MAX)
        size = length // n
        cur = s
        for i in range(n):
            nxt = e if i == n - 1 else cur + size
            blocks.append(Block(slot.date, cur, nxt))
            cur = nxt
    return blocks


def fill_block(block: Block, queue: list[list], subject_id_of: dict[int, int] | None = None) -> list[PlannedSession]:
    """Fill one block from the front of `queue`, a list of [TopicInput, remaining_minutes].

    A topic bigger than the block continues in the next block; a topic smaller than the block
    is followed by the next topic. Mutates `queue` (consumes minutes, pops finished topics).
    """
    sessions: list[PlannedSession] = []
    cursor, remaining = block.start, block.minutes
    while queue and remaining >= MIN_FRAGMENT:
        topic: TopicInput = queue[0][0]
        take = min(remaining, queue[0][1])
        sessions.append(PlannedSession(block.date, from_min(cursor), from_min(cursor + take), topic.subject_id, topic.id))
        cursor += take
        remaining -= take
        queue[0][1] -= take
        if queue[0][1] <= 0:
            queue.pop(0)
    return sessions
