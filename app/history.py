from threading import Lock

from app.models import ChatMessage

_history: list[ChatMessage] = []
_history_lock = Lock()


def get_history() -> list[ChatMessage]:
    with _history_lock:
        return list(_history)


def push_message(message: ChatMessage) -> None:
    with _history_lock:
        _history.append(message)


def clear_history() -> None:
    with _history_lock:
        _history.clear()
