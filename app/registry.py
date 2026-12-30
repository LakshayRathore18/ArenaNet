"""Allocate invite codes and track the tasks that own live rooms."""

import asyncio
import logging
from collections.abc import Callable
from functools import partial
from secrets import choice
from time import monotonic
from uuid import uuid4

from app.metrics import Metrics
from app.protocol import CODE_ALPHABET, CODE_LENGTH, ErrorReason, Game
from app.room import Outbox, Room

ROOM_CAPACITY = 100
CODE_ATTEMPTS = 16
logger = logging.getLogger(__name__)


def new_code() -> str:
    return "".join(choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


class Registry:
    def __init__(
        self,
        *,
        clock: Callable[[], float] = monotonic,
        code_factory: Callable[[], str] = new_code,
        capacity: int = ROOM_CAPACITY,
    ) -> None:
        self.rooms: dict[str, Room] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        self._clock = clock
        self._code_factory = code_factory
        self._capacity = capacity
        self.accepting = True
        self.metrics = Metrics()

    def create(self, connection: Outbox, game: Game = "grid") -> Room | ErrorReason:
        if not self.accepting or len(self.rooms) >= self._capacity:
            return "busy"

        for _ in range(CODE_ATTEMPTS):
            code = self._code_factory()
            if code not in self.rooms:
                room = Room(
                    str(uuid4()),
                    code,
                    connection,
                    game=game,
                    clock=self._clock,
                    metrics=self.metrics,
                )
                self.rooms[code] = room
                task = asyncio.create_task(
                    self._run(room), name=f"room:{room.match_id}"
                )
                self._tasks.add(task)
                task.add_done_callback(partial(self._retire, room))
                return room
        return "busy"

    def find(self, code: str) -> Room | None:
        room = self.rooms.get(code)
        if not self.accepting or room is None or room.closed.is_set():
            return None
        return room

    def _remove(self, room: Room) -> None:
        if self.rooms.get(room.code) is room:
            del self.rooms[room.code]

    async def _run(self, room: Room) -> None:
        try:
            await room.run()
        finally:
            self._remove(room)

    def _retire(self, room: Room, task: asyncio.Task[None]) -> None:
        # A task cancelled before its first instruction has no finally block.
        if not room.closed.is_set():
            room.close()
            self._remove(room)
        self._tasks.discard(task)
        if not task.cancelled() and (exc := task.exception()) is not None:
            logger.error("Room task failed", exc_info=exc)

    async def shutdown(self) -> None:
        self.accepting = False
        tasks = tuple(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
