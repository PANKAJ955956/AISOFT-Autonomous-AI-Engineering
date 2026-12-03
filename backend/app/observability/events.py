"""Live workflow event bus supporting Server-Sent Events (SSE)."""

import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, AsyncGenerator


class WorkflowEventBus:
    """In-process pub/sub event bus for live UI streaming (and audit replay)."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._history: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def publish(self, workflow_id: str, event_type: str, data: dict[str, Any]) -> None:
        event = {
            "workflow_id": workflow_id,
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        history = self._history[workflow_id]
        history.append(event)
        if len(history) > 200:
            del history[: len(history) - 200]

        for channel in (workflow_id, "*"):
            for queue in list(self._subscribers.get(channel, set())):
                try:
                    queue.put_nowait(event)
                except asyncio.QueueFull:
                    pass

    async def subscribe(self, workflow_id: str = "*") -> AsyncGenerator[str, None]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._subscribers[workflow_id].add(queue)
        try:
            # Replay recent events on connect for immediate context
            for item in self._history.get(workflow_id, [])[-20:]:
                yield f"data: {json.dumps(item)}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield f": keepalive {datetime.now(timezone.utc).isoformat()}\n\n"
        finally:
            self._subscribers[workflow_id].discard(queue)

    def get_recent_events(self, workflow_id: str) -> list[dict[str, Any]]:
        return list(self._history.get(workflow_id, []))


event_bus = WorkflowEventBus()
