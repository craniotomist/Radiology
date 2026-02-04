"""Notion API 클라이언트"""

import os
from typing import Optional

from notion_client import Client

from ..models import Subspecialty, Tip


class NotionSync:
    """Notion 동기화 클라이언트"""

    def __init__(
        self,
        token: Optional[str] = None,
        parent_page_id: Optional[str] = None,
    ):
        """
        Args:
            token: Notion Integration Token (환경변수 NOTION_TOKEN에서도 읽음)
            parent_page_id: 팁을 저장할 상위 페이지 ID (환경변수 NOTION_PARENT_PAGE_ID에서도 읽음)
        """
        self.token = token or os.environ.get("NOTION_TOKEN")
        self.parent_page_id = parent_page_id or os.environ.get("NOTION_PARENT_PAGE_ID")

        if self.token:
            self.client = Client(auth=self.token)
        else:
            self.client = None

        # 캐시: subspecialty -> database_id
        self._database_cache: dict[str, str] = {}
        # 캐시: (subspecialty, disease_entity) -> page_id
        self._disease_page_cache: dict[tuple[str, str], str] = {}

    def is_available(self) -> bool:
        """Notion API 사용 가능 여부"""
        return self.client is not None and self.parent_page_id is not None

    def setup_structure(self) -> dict[str, str]:
        """
        Notion에 subspecialty별 데이터베이스 구조 생성

        Returns:
            subspecialty -> database_id 매핑
        """
        if not self.is_available():
            raise RuntimeError("Notion API가 설정되지 않았습니다.")

        # 각 subspecialty별 데이터베이스 생성
        for subspec in Subspecialty:
            if subspec == Subspecialty.UNKNOWN:
                continue

            korean_name = Subspecialty.get_korean_name(subspec.value)
            db_id = self._get_or_create_database(
                title=f"📚 {korean_name} ({subspec.value})",
                subspecialty=subspec.value,
            )
            self._database_cache[subspec.value] = db_id

        return self._database_cache

    def _get_or_create_database(self, title: str, subspecialty: str) -> str:
        """데이터베이스 조회 또는 생성"""
        # 기존 데이터베이스 검색
        try:
            response = self.client.search(
                query=title,
                filter={"property": "object", "value": "database"},
            )

            for result in response.get("results", []):
                if result["object"] == "database":
                    db_title = "".join(
                        t.get("plain_text", "")
                        for t in result.get("title", [])
                    )
                    if subspecialty in db_title:
                        return result["id"]
        except Exception:
            pass

        # 새 데이터베이스 생성
        response = self.client.databases.create(
            parent={"type": "page_id", "page_id": self.parent_page_id},
            title=[{"type": "text", "text": {"content": title}}],
            properties={
                "Title": {"title": {}},
                "Disease Entity": {
                    "select": {},
                },
                "Modality": {
                    "select": {
                        "options": [
                            {"name": "CT", "color": "blue"},
                            {"name": "MRI", "color": "purple"},
                            {"name": "US", "color": "green"},
                            {"name": "XR", "color": "yellow"},
                            {"name": "PET", "color": "orange"},
                            {"name": "Mammography", "color": "pink"},
                            {"name": "Fluoroscopy", "color": "gray"},
                            {"name": "Angiography", "color": "red"},
                        ]
                    }
                },
                "Tags": {"multi_select": {}},
                "Confidence": {"number": {"format": "percent"}},
                "Source": {"rich_text": {}},
                "Created": {"date": {}},
            },
        )

        return response["id"]

    def sync_tip(self, tip: Tip) -> str:
        """
        팁을 Notion에 동기화

        Args:
            tip: 동기화할 팁

        Returns:
            생성/업데이트된 Notion 페이지 ID
        """
        if not self.is_available():
            raise RuntimeError("Notion API가 설정되지 않았습니다.")

        subspecialty = tip.subspecialty
        if isinstance(subspecialty, Subspecialty):
            subspecialty = subspecialty.value

        # 데이터베이스 ID 조회
        db_id = self._database_cache.get(subspecialty)
        if not db_id:
            # 캐시에 없으면 구조 생성
            self.setup_structure()
            db_id = self._database_cache.get(subspecialty)

        if not db_id:
            # UNKNOWN인 경우 기본 데이터베이스 사용
            if not self._database_cache:
                self.setup_structure()
            db_id = list(self._database_cache.values())[0] if self._database_cache else None

        if not db_id:
            raise RuntimeError(f"데이터베이스를 찾을 수 없습니다: {subspecialty}")

        # 기존 페이지 업데이트 또는 새 페이지 생성
        if tip.notion_page_id:
            return self._update_page(tip)
        else:
            return self._create_page(db_id, tip)

    def _create_page(self, database_id: str, tip: Tip) -> str:
        """새 페이지 생성"""
        # 제목: 팁 내용의 처음 50자
        title = tip.content[:50] + "..." if len(tip.content) > 50 else tip.content

        properties = {
            "Title": {"title": [{"text": {"content": title}}]},
            "Disease Entity": {"select": {"name": tip.disease_entity}},
            "Confidence": {"number": tip.confidence},
            "Created": {"date": {"start": tip.created_at.isoformat()}},
        }

        if tip.modality:
            properties["Modality"] = {"select": {"name": tip.modality}}

        if tip.tags:
            properties["Tags"] = {
                "multi_select": [{"name": tag} for tag in tip.tags[:5]]
            }

        if tip.source:
            properties["Source"] = {
                "rich_text": [{"text": {"content": tip.source}}]
            }

        # 페이지 생성
        response = self.client.pages.create(
            parent={"database_id": database_id},
            properties=properties,
            children=[
                {
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [{"type": "text", "text": {"content": tip.content}}]
                    },
                }
            ],
        )

        return response["id"]

    def _update_page(self, tip: Tip) -> str:
        """기존 페이지 업데이트"""
        title = tip.content[:50] + "..." if len(tip.content) > 50 else tip.content

        properties = {
            "Title": {"title": [{"text": {"content": title}}]},
            "Disease Entity": {"select": {"name": tip.disease_entity}},
            "Confidence": {"number": tip.confidence},
        }

        if tip.modality:
            properties["Modality"] = {"select": {"name": tip.modality}}

        if tip.tags:
            properties["Tags"] = {
                "multi_select": [{"name": tag} for tag in tip.tags[:5]]
            }

        if tip.source:
            properties["Source"] = {
                "rich_text": [{"text": {"content": tip.source}}]
            }

        self.client.pages.update(
            page_id=tip.notion_page_id,
            properties=properties,
        )

        return tip.notion_page_id

    def sync_all_tips(self, tips: list[Tip]) -> dict[int, str]:
        """
        여러 팁을 Notion에 동기화

        Args:
            tips: 동기화할 팁 목록

        Returns:
            tip_id -> notion_page_id 매핑
        """
        result = {}

        for tip in tips:
            try:
                page_id = self.sync_tip(tip)
                if tip.id:
                    result[tip.id] = page_id
            except Exception as e:
                print(f"팁 동기화 실패 (ID: {tip.id}): {e}")

        return result

    def get_database_url(self, subspecialty: str) -> Optional[str]:
        """subspecialty의 Notion 데이터베이스 URL 반환"""
        db_id = self._database_cache.get(subspecialty)
        if db_id:
            # 하이픈 제거
            clean_id = db_id.replace("-", "")
            return f"https://notion.so/{clean_id}"
        return None
