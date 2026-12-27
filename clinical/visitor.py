"""Remembers a demo visitor's earlier answers in a cookie.

The public demo runs as several short-lived copies that share no memory. So the visitor's
browser carries the questions already answered, and each copy replays them to rebuild the
history. A visitor can clear the cookie to start again, which is acceptable only because
the demo holds made-up patients. The normal server keeps its history to itself.
"""
import base64
import binascii
import json
import zlib

from pydantic import ValidationError

from . import query
from .history import History

COOKIE = "answered"
MAX_QUESTIONS = 20
MAX_BYTES = 20_000  # unpacked size, so a tiny cookie cannot expand to fill the memory


def pack(questions: list[query.Query]) -> str:
    """Browsers allow about 4,000 characters, so the oldest questions go first."""
    questions = questions[-MAX_QUESTIONS:]
    while True:
        text = json.dumps([q.model_dump(exclude_defaults=True) for q in questions])
        packed = base64.urlsafe_b64encode(zlib.compress(text.encode())).decode()
        if len(packed) < 3500 and len(text) < MAX_BYTES:
            return packed
        questions = questions[1:]


def unpack(cookie: str | None) -> list[query.Query]:
    """Anything that is not a cookie of ours counts as no history."""
    try:
        text = zlib.decompressobj().decompress(base64.urlsafe_b64decode(cookie or ""), MAX_BYTES)
        return [query.Query.model_validate(q) for q in json.loads(text)][-MAX_QUESTIONS:]
    except (binascii.Error, zlib.error, ValueError, TypeError, RecursionError, ValidationError):
        return []


def replay(con, questions: list[query.Query]) -> History:
    history = History()
    for q in questions:
        try:
            query.count(con, q, history)
        except query.QueryError:
            continue  # an edited cookie: the question was never answered
    return history
