"""In-memory message passing and shared-memory synchronization models."""

from __future__ import annotations

import queue
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Message:
    sender: str
    recipient: str
    payload: bytes
    created_at: float

    @classmethod
    def create(cls, sender: str, recipient: str, payload: bytes) -> Message:
        if not sender or not recipient or not isinstance(payload, bytes):
            raise ValueError("Message requires sender, recipient, and byte payload.")
        return cls(sender, recipient, payload, time.monotonic())


class MessageQueue:
    """Bounded, thread-safe message queue for deterministic process labels."""

    def __init__(self, maxsize: int = 0) -> None:
        if maxsize < 0:
            raise ValueError("Queue capacity cannot be negative.")
        self._maxsize = maxsize
        self._messages: deque[Message] = deque()
        self._condition = threading.Condition()

    def send(self, message: Message, block: bool = False, timeout: float | None = None) -> None:
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._condition:
            while self._maxsize and len(self._messages) >= self._maxsize:
                if not block:
                    raise queue.Full
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    raise queue.Full
                self._condition.wait(remaining)
            self._messages.append(message)
            self._condition.notify_all()

    def receive(
        self, recipient: str | None = None, block: bool = False, timeout: float | None = None
    ) -> Message:
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._condition:
            while True:
                index = next(
                    (
                        position
                        for position, message in enumerate(self._messages)
                        if recipient is None or message.recipient == recipient
                    ),
                    None,
                )
                if index is not None:
                    message = self._messages[index]
                    del self._messages[index]
                    self._condition.notify_all()
                    return message
                if not block:
                    raise queue.Empty
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    raise queue.Empty
                self._condition.wait(remaining)

    @property
    def size(self) -> int:
        with self._condition:
            return len(self._messages)


class ProducerConsumerBuffer:
    """Bounded blocking buffer with deterministic transfer counters."""

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("Producer-consumer capacity must be positive.")
        self._queue: queue.Queue[bytes] = queue.Queue(capacity)
        self.produced = 0
        self.consumed = 0

    def produce(self, item: bytes, timeout: float | None = None) -> None:
        self._queue.put(item, timeout=timeout)
        self.produced += 1

    def consume(self, timeout: float | None = None) -> bytes:
        item = self._queue.get(timeout=timeout)
        self.consumed += 1
        return item

    @property
    def size(self) -> int:
        return self._queue.qsize()


class SharedMemory:
    """Fixed-capacity byte region guarded by a lock."""

    def __init__(self, capacity_bytes: int) -> None:
        if capacity_bytes < 1:
            raise ValueError("Shared memory capacity must be positive.")
        self._buffer = bytearray(capacity_bytes)
        self._lock = threading.RLock()

    @property
    def capacity_bytes(self) -> int:
        return len(self._buffer)

    def write(self, offset: int, data: bytes) -> None:
        self._validate_range(offset, len(data))
        with self._lock:
            self._buffer[offset : offset + len(data)] = data

    def read(self, offset: int, size: int) -> bytes:
        self._validate_range(offset, size)
        with self._lock:
            return bytes(self._buffer[offset : offset + size])

    def _validate_range(self, offset: int, size: int) -> None:
        if offset < 0 or size < 0 or offset + size > len(self._buffer):
            raise ValueError("Shared-memory range is outside allocated capacity.")


class EventBus:
    """Synchronous topic-based event communication."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[object], None]]] = {}

    def subscribe(self, topic: str, callback: Callable[[object], None]) -> None:
        if not topic:
            raise ValueError("Event topic must not be empty.")
        self._subscribers.setdefault(topic, []).append(callback)

    def publish(self, topic: str, payload: object) -> int:
        callbacks = tuple(self._subscribers.get(topic, ()))
        for callback in callbacks:
            callback(payload)
        return len(callbacks)
