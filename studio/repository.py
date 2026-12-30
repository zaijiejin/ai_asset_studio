"""SQLite asset index and atomic local PNG storage."""

from __future__ import annotations

import io
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from PIL import Image, ImageOps, UnidentifiedImageError

from .models import AssetRecord


class AssetRepository:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.image_dir = self.data_dir / "images"
        self.database_path = self.data_dir / "assets.sqlite3"
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(str(self.database_path), timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS assets (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS assets_created_idx ON assets(created_at DESC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS assets_kind_idx ON assets(kind, created_at DESC)"
            )

    def save(
        self,
        *,
        kind: str,
        provider: str,
        prompt: str,
        image_bytes: bytes,
        metadata: Dict[str, Any],
    ) -> AssetRecord:
        if len(image_bytes) > 50_000_000:
            raise ValueError("生成图片超过 50 MB，无法保存。")
        try:
            with Image.open(io.BytesIO(image_bytes)) as source:
                if source.width * source.height > 40_000_000:
                    raise ValueError("生成图片像素过大，无法保存。")
                source.load()
                image = ImageOps.exif_transpose(source)
                has_alpha = "A" in image.getbands() or "transparency" in image.info
                image = image.convert("RGBA" if has_alpha else "RGB")
                width, height = image.size
                normalized = io.BytesIO()
                image.save(normalized, format="PNG")
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise ValueError("生成结果不是有效的图片文件。") from exc

        asset_id = uuid.uuid4().hex
        created_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        destination = self.image_dir / (asset_id + ".png")
        temporary = self.image_dir / (asset_id + ".tmp")
        record = AssetRecord(
            id=asset_id,
            kind=kind,
            provider=provider,
            prompt=prompt,
            file_path=str(destination),
            created_at=created_at,
            width=width,
            height=height,
            metadata=metadata,
        )
        try:
            with open(temporary, "wb") as handle:
                handle.write(normalized.getvalue())
            os.replace(temporary, destination)
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO assets
                    (id, kind, provider, prompt, file_path, created_at, width, height, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.id,
                        record.kind,
                        record.provider,
                        record.prompt,
                        record.file_path,
                        record.created_at,
                        record.width,
                        record.height,
                        json.dumps(record.metadata, ensure_ascii=False),
                    ),
                )
        except Exception:
            temporary.unlink(missing_ok=True)
            destination.unlink(missing_ok=True)
            raise
        return record

    def list_assets(
        self, limit: int = 50, kind: Optional[str] = None, offset: int = 0
    ) -> List[AssetRecord]:
        if limit < 1 or limit > 500:
            raise ValueError("limit must be between 1 and 500")
        if not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        with self._connect() as connection:
            if kind is None:
                rows = connection.execute(
                    "SELECT * FROM assets ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM assets WHERE kind = ? ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                    (kind, limit, offset),
                ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def get_asset(self, asset_id: str) -> Optional[AssetRecord]:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        return self._row_to_record(row) if row is not None else None

    def count_assets(self, kind: Optional[str] = None) -> int:
        with self._connect() as connection:
            if kind is None:
                row = connection.execute("SELECT COUNT(*) AS total FROM assets").fetchone()
            else:
                row = connection.execute(
                    "SELECT COUNT(*) AS total FROM assets WHERE kind = ?", (kind,)
                ).fetchone()
        return int(row["total"])

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> AssetRecord:
        return AssetRecord(
            id=row["id"],
            kind=row["kind"],
            provider=row["provider"],
            prompt=row["prompt"],
            file_path=row["file_path"],
            created_at=row["created_at"],
            width=row["width"],
            height=row["height"],
            metadata=json.loads(row["metadata_json"]),
        )
