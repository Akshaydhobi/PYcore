import queue

import pytest

from pycore.ipc import EventBus, Message, MessageQueue, SharedMemory


def test_message_queue_receives_by_recipient_without_reordering() -> None:
    messages = MessageQueue(maxsize=3)
    first = Message.create("p1", "p2", b"first")
    second = Message.create("p1", "p3", b"second")
    messages.send(first)
    messages.send(second)

    assert messages.receive("p3") == second
    assert messages.receive("p2") == first
    with pytest.raises(queue.Empty):
        messages.receive()


def test_shared_memory_bounds_and_event_delivery() -> None:
    memory = SharedMemory(8)
    memory.write(2, b"core")
    assert memory.read(2, 4) == b"core"
    with pytest.raises(ValueError, match="outside"):
        memory.write(7, b"too long")

    bus = EventBus()
    received = []
    bus.subscribe("ready", received.append)
    assert bus.publish("ready", {"tick": 1}) == 1
    assert received == [{"tick": 1}]
