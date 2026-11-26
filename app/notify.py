"""Notification Service (external dependency, stubbed).

In production this would be email/SMS the church already has. The prototype
records messages in memory and can be switched off to prove that overdue
visibility never depends on it.
"""


class NotificationUnavailable(Exception):
    pass


class StubNotifier:
    def __init__(self, available=True):
        self.available = available
        self.sent = []

    def send(self, recipient, message):
        if not self.available:
            raise NotificationUnavailable("notification service is down")
        self.sent.append((recipient, message))
