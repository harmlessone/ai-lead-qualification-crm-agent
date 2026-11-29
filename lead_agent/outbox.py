from __future__ import annotations

from typing import Protocol

from .models import FollowUpMessage


class FollowUpSender(Protocol):
    def send(self, message: FollowUpMessage) -> None: ...


class RecordingFollowUpSender:
    def __init__(self) -> None:
        self.sent: list[FollowUpMessage] = []

    def send(self, message: FollowUpMessage) -> None:
        self.sent.append(message)


class ReliableOutbox:
    def __init__(self, sender: FollowUpSender, max_attempts: int = 3) -> None:
        if max_attempts <= 0:
            raise ValueError("max_attempts must be positive")
        self.sender = sender
        self.max_attempts = max_attempts
        self.dead_letters: list[FollowUpMessage] = []

    def deliver(self, message: FollowUpMessage) -> bool:
        for _ in range(self.max_attempts):
            try:
                self.sender.send(message)
                return True
            except RuntimeError:
                continue
        self.dead_letters.append(message)
        return False
