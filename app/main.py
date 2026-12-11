"""The inbox retriever's HTTP API (Romdex retrieval contract v1.0)."""

from __future__ import annotations

from typing import Any

from pathlib import Path

from romdex_retriever import Candidate, FetchRequest, ListRequest, Retriever, SearchRequest, Work, env, error

from .inbox import Inbox

VERSION = "0.1.0"

SETTINGS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "keepOriginals": {
            "type": "boolean", "default": False, "title": "Keep originals",
            "description": "Copy what's dropped in instead of moving it out of the inbox.",
        },
        "settleSeconds": {
            "type": "integer", "minimum": 0, "maximum": 3600, "default": 30, "title": "Wait for copying to finish",
            "description": "Seconds something has to be left unchanged before it's taken, so a half-copied file isn't.",
        },
        "minScore": {
            "type": "number", "minimum": 0, "maximum": 1, "default": 0.5, "title": "Lowest name match",
            "description": "When searching, items named less like the game than this aren't offered. Checksum matches always are.",
        },
    },
}

retriever = Retriever({
    "id": "romdex.retrieval.inbox",
    "name": "Inbox folder",
    "version": VERSION,
    "contractVersion": "1.0",
    "description": "Takes the dumps you drop into a folder. Romdex works out what each is by its checksums.",
    "homepage": "https://github.com/Dextrd/romdex-retriever-inbox",
    "settingsSchema": SETTINGS_SCHEMA,
    "access": {"network": [], "files": ["inbox (read, and write when moving files out)", "staging (write)"]},
})
app = retriever.app
inbox = Inbox(env("INBOX_ROOT", "/inbox"))


def _settle(settings: dict[str, Any]) -> float:
    return float(settings.get("settleSeconds", 30))


def _mounted() -> None:
    if not inbox.root.is_dir():
        raise error(503, f"The inbox folder {inbox.root} isn't mounted.", "source-unavailable")


@retriever.on_health
def health(settings: dict[str, Any]) -> dict[str, Any]:
    if not inbox.root.is_dir():
        return {"status": "unhealthy", "message": f"The inbox folder {inbox.root} isn't mounted."}
    count = len(inbox.items(_settle(settings)))
    return {"status": "healthy", "message": f"{count} item{'' if count == 1 else 's'} waiting in the inbox"}


@retriever.on_list
def list_items(request: ListRequest) -> list[Candidate]:
    _mounted()
    return [inbox.candidate(i) for i in inbox.items(_settle(request.settings))]


@retriever.on_search
def search(request: SearchRequest) -> list[Candidate]:
    _mounted()
    return inbox.search(request.target, max(1, min(request.limit, 25)), request.settings)


@retriever.on_fetch
def fetch(request: FetchRequest, directory: Path) -> Work:
    return lambda job: inbox.fetch(job, request.candidate.candidate_id, directory, request.settings)
