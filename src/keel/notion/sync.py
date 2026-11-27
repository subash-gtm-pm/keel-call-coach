"""Notion Battlecards database sync.

Mock mode stores pages in out/notion/store.json and is idempotent on `Key`.
Live mode uses the official Notion API: query by Key, then create or update.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from keel.models import Battlecard, NotionUpsert


class NotionError(RuntimeError):
    pass


def markdown_to_blocks(markdown: str) -> list[dict]:
    blocks: list[dict] = []
    paragraph: list[str] = []

    def flush() -> None:
        if not paragraph:
            return
        text = "\n".join(paragraph).strip()
        paragraph.clear()
        if not text:
            return
        blocks.append(_block("paragraph", text))

    for raw in markdown.splitlines():
        line = raw.rstrip()
        if not line:
            flush()
            continue
        if line.startswith("### "):
            flush()
            blocks.append(_block("heading_3", line[4:]))
        elif line.startswith("## "):
            flush()
            blocks.append(_block("heading_2", line[3:]))
        elif line.startswith("# "):
            flush()
            blocks.append(_block("heading_1", line[2:]))
        elif line.startswith("> "):
            flush()
            blocks.append(_block("quote", line[2:]))
        else:
            paragraph.append(line)
    flush()
    return blocks


def _block(kind: str, text: str) -> dict:
    return {
        "object": "block",
        "type": kind,
        kind: {"rich_text": [{"type": "text", "text": {"content": text[:2000]}}]},
    }


def page_properties(card: Battlecard) -> dict:
    return {
        "Name": {"title": [{"type": "text", "text": {"content": card.title}}]},
        "Key": {"rich_text": [{"type": "text", "text": {"content": card.key}}]},
        "Version": {"number": card.version},
        "Content hash": {"rich_text": [{"type": "text", "text": {"content": card.content_hash}}]},
        "Kind": {"select": {"name": card.kind}},
    }


def create_request(card: Battlecard, database_id: str) -> dict:
    return {
        "method": "POST",
        "url": "https://api.notion.com/v1/pages",
        "body": {
            "parent": {"database_id": database_id},
            "properties": page_properties(card),
            "children": markdown_to_blocks(card.markdown),
        },
    }


def update_request(card: Battlecard, page_id: str) -> dict:
    return {
        "method": "PATCH",
        "url": f"https://api.notion.com/v1/pages/{page_id}",
        "body": {"properties": page_properties(card)},
    }


def query_request(database_id: str, key: str) -> dict:
    return {
        "method": "POST",
        "url": f"https://api.notion.com/v1/databases/{database_id}/query",
        "body": {"filter": {"property": "Key", "rich_text": {"equals": key}}},
    }


class MockNotion:
    """File-backed database. A second upsert with the same content hash does not write a new page."""

    def __init__(self, path: Path, database_id: str = "mock-battlecards") -> None:
        self.path = path
        self.database_id = database_id
        self.pages = self._load()

    def _load(self) -> dict:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.pages, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    def upsert_many(self, cards: list[Battlecard]) -> list[NotionUpsert]:
        results = [self.upsert(card) for card in cards]
        self._save()
        return results

    def upsert(self, card: Battlecard) -> NotionUpsert:
        existing = self.pages.get(card.key)
        if existing is None:
            page_id = f"mock_{card.key.replace(':', '_')}"
            request = create_request(card, self.database_id)
            self.pages[card.key] = {
                "notion_page_id": page_id,
                "content_hash": card.content_hash,
                "version": card.version,
                "title": card.title,
            }
            return NotionUpsert(
                external_key=card.key,
                action="created",
                notion_page_id=page_id,
                content_hash=card.content_hash,
                request=request,
            )
        if existing["content_hash"] == card.content_hash:
            return NotionUpsert(
                external_key=card.key,
                action="unchanged",
                notion_page_id=existing["notion_page_id"],
                content_hash=card.content_hash,
                request=update_request(card, existing["notion_page_id"]),
            )
        request = update_request(card, existing["notion_page_id"])
        existing["content_hash"] = card.content_hash
        existing["version"] = card.version
        existing["title"] = card.title
        return NotionUpsert(
            external_key=card.key,
            action="updated",
            notion_page_id=existing["notion_page_id"],
            content_hash=card.content_hash,
            request=request,
        )


class LiveNotion:
    def __init__(self, token: str, database_id: str, version: str = "2022-06-28") -> None:
        if not token or not database_id:
            raise NotionError("NOTION_TOKEN and NOTION_DATABASE_ID are required for live sync.")
        self.token = token
        self.database_id = database_id
        self.version = version

    def _headers(self) -> dict[str, str]:
        return {
            "authorization": f"Bearer {self.token}",
            "notion-version": self.version,
            "content-type": "application/json",
        }

    def upsert_many(self, cards: list[Battlecard]) -> list[NotionUpsert]:
        return [self.upsert(card) for card in cards]

    def upsert(self, card: Battlecard) -> NotionUpsert:
        query = query_request(self.database_id, card.key)
        found = httpx.post(query["url"], headers=self._headers(), json=query["body"], timeout=30)
        found.raise_for_status()
        results = found.json().get("results") or []
        if not results:
            request = create_request(card, self.database_id)
            created = httpx.post(
                request["url"], headers=self._headers(), json=request["body"], timeout=30
            )
            created.raise_for_status()
            page_id = created.json()["id"]
            return NotionUpsert(
                external_key=card.key,
                action="created",
                notion_page_id=page_id,
                content_hash=card.content_hash,
                request=request,
            )
        page_id = results[0]["id"]
        existing_hash = _read_rich_text(results[0], "Content hash")
        if existing_hash == card.content_hash:
            return NotionUpsert(
                external_key=card.key,
                action="unchanged",
                notion_page_id=page_id,
                content_hash=card.content_hash,
                request=update_request(card, page_id),
            )
        request = update_request(card, page_id)
        updated = httpx.patch(
            request["url"], headers=self._headers(), json=request["body"], timeout=30
        )
        updated.raise_for_status()
        return NotionUpsert(
            external_key=card.key,
            action="updated",
            notion_page_id=page_id,
            content_hash=card.content_hash,
            request=request,
        )


def _read_rich_text(page: dict, name: str) -> str:
    prop = (page.get("properties") or {}).get(name) or {}
    chunks = prop.get("rich_text") or []
    return "".join(chunk.get("plain_text", "") for chunk in chunks)
