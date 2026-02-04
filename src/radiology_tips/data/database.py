"""SQLite 데이터베이스 관리"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..models import Subspecialty, Tip


class Database:
    """판독 팁 저장을 위한 SQLite 데이터베이스"""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = str(Path.home() / ".radiology_tips" / "tips.db")

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """데이터베이스 연결 획득"""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """데이터베이스 초기화"""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tips (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    subspecialty TEXT NOT NULL,
                    disease_entity TEXT NOT NULL,
                    tags TEXT DEFAULT '[]',
                    modality TEXT,
                    source TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    notion_page_id TEXT,
                    confidence REAL DEFAULT 1.0
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_subspecialty ON tips(subspecialty)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_disease_entity ON tips(disease_entity)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_subspecialty_disease
                ON tips(subspecialty, disease_entity)
            """)
            conn.commit()

    def add_tip(self, tip: Tip) -> int:
        """팁 추가"""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tips
                (content, subspecialty, disease_entity, tags, modality, source,
                 created_at, updated_at, notion_page_id, confidence)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tip.content,
                    tip.subspecialty if isinstance(tip.subspecialty, str) else tip.subspecialty.value,
                    tip.disease_entity,
                    json.dumps(tip.tags, ensure_ascii=False),
                    tip.modality,
                    tip.source,
                    tip.created_at.isoformat(),
                    tip.updated_at.isoformat(),
                    tip.notion_page_id,
                    tip.confidence,
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def get_tip(self, tip_id: int) -> Optional[Tip]:
        """팁 조회"""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM tips WHERE id = ?", (tip_id,)
            ).fetchone()
            if row:
                return self._row_to_tip(row)
            return None

    def get_all_tips(self) -> list[Tip]:
        """모든 팁 조회"""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM tips ORDER BY subspecialty, disease_entity, created_at DESC"
            ).fetchall()
            return [self._row_to_tip(row) for row in rows]

    def get_tips_by_subspecialty(self, subspecialty: Subspecialty) -> list[Tip]:
        """세부 전공별 팁 조회"""
        with self._get_connection() as conn:
            value = subspecialty if isinstance(subspecialty, str) else subspecialty.value
            rows = conn.execute(
                """
                SELECT * FROM tips
                WHERE subspecialty = ?
                ORDER BY disease_entity, created_at DESC
                """,
                (value,),
            ).fetchall()
            return [self._row_to_tip(row) for row in rows]

    def get_tips_by_disease(
        self, subspecialty: Subspecialty, disease_entity: str
    ) -> list[Tip]:
        """질환별 팁 조회"""
        with self._get_connection() as conn:
            value = subspecialty if isinstance(subspecialty, str) else subspecialty.value
            rows = conn.execute(
                """
                SELECT * FROM tips
                WHERE subspecialty = ? AND disease_entity = ?
                ORDER BY created_at DESC
                """,
                (value, disease_entity),
            ).fetchall()
            return [self._row_to_tip(row) for row in rows]

    def search_tips(self, query: str) -> list[Tip]:
        """팁 검색"""
        with self._get_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM tips
                WHERE content LIKE ? OR tags LIKE ? OR disease_entity LIKE ?
                ORDER BY subspecialty, disease_entity, created_at DESC
                """,
                (f"%{query}%", f"%{query}%", f"%{query}%"),
            ).fetchall()
            return [self._row_to_tip(row) for row in rows]

    def update_tip(self, tip: Tip) -> bool:
        """팁 수정"""
        if tip.id is None:
            return False

        tip.updated_at = datetime.now()
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE tips SET
                    content = ?,
                    subspecialty = ?,
                    disease_entity = ?,
                    tags = ?,
                    modality = ?,
                    source = ?,
                    updated_at = ?,
                    notion_page_id = ?,
                    confidence = ?
                WHERE id = ?
                """,
                (
                    tip.content,
                    tip.subspecialty if isinstance(tip.subspecialty, str) else tip.subspecialty.value,
                    tip.disease_entity,
                    json.dumps(tip.tags, ensure_ascii=False),
                    tip.modality,
                    tip.source,
                    tip.updated_at.isoformat(),
                    tip.notion_page_id,
                    tip.confidence,
                    tip.id,
                ),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_tip(self, tip_id: int) -> bool:
        """팁 삭제"""
        with self._get_connection() as conn:
            cursor = conn.execute("DELETE FROM tips WHERE id = ?", (tip_id,))
            conn.commit()
            return cursor.rowcount > 0

    def get_statistics(self) -> dict:
        """통계 조회"""
        with self._get_connection() as conn:
            total = conn.execute("SELECT COUNT(*) FROM tips").fetchone()[0]

            by_subspecialty = {}
            rows = conn.execute(
                """
                SELECT subspecialty, COUNT(*) as count
                FROM tips GROUP BY subspecialty
                """
            ).fetchall()
            for row in rows:
                by_subspecialty[row["subspecialty"]] = row["count"]

            by_disease = {}
            rows = conn.execute(
                """
                SELECT subspecialty, disease_entity, COUNT(*) as count
                FROM tips GROUP BY subspecialty, disease_entity
                """
            ).fetchall()
            for row in rows:
                key = f"{row['subspecialty']}/{row['disease_entity']}"
                by_disease[key] = row["count"]

            return {
                "total": total,
                "by_subspecialty": by_subspecialty,
                "by_disease": by_disease,
            }

    def get_unsynced_tips(self) -> list[Tip]:
        """Notion에 동기화되지 않은 팁 조회"""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM tips WHERE notion_page_id IS NULL"
            ).fetchall()
            return [self._row_to_tip(row) for row in rows]

    def _row_to_tip(self, row: sqlite3.Row) -> Tip:
        """Row를 Tip 객체로 변환"""
        return Tip(
            id=row["id"],
            content=row["content"],
            subspecialty=Subspecialty(row["subspecialty"]),
            disease_entity=row["disease_entity"],
            tags=json.loads(row["tags"]) if row["tags"] else [],
            modality=row["modality"],
            source=row["source"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            notion_page_id=row["notion_page_id"],
            confidence=row["confidence"],
        )
