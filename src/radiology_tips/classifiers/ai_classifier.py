"""AI 기반 분류기 (Claude/OpenAI API 사용)"""

import json
import os
from typing import Optional

from .base import BaseClassifier
from .keyword import KeywordClassifier
from ..models import ClassificationResult, DISEASE_ENTITIES, Subspecialty


CLASSIFICATION_PROMPT = """당신은 영상의학과 전문의입니다. 아래 판독 팁을 분석하여 적절한 분류를 제시해주세요.

## 판독 팁:
{tip_content}

## 분류 기준:

### Subspecialty (세부 전공):
- chest: 흉부영상의학 (폐, 기관지, 종격동, 흉막, 흉벽)
- abdomen: 복부영상의학 (간, 담도, 췌장, 비장, 소화관, 복막)
- neuro: 신경영상의학 (뇌, 척수, 척추)
- msk: 근골격영상의학 (뼈, 관절, 근육, 인대, 건)
- breast: 유방영상의학
- head_neck: 두경부영상의학 (갑상선, 침샘, 인두, 후두, 부비동)
- pediatric: 소아영상의학
- emergency: 응급영상의학 (외상, 급성복증)
- intervention: 인터벤션영상의학 (시술, 중재적 시술)
- nuclear: 핵의학영상 (PET, SPECT, 스캔)
- cardiac: 심장영상의학
- genitourinary: 비뇨생식기영상의학 (신장, 방광, 전립선, 자궁, 난소)
- unknown: 분류 불가

### 각 Subspecialty별 Disease Entity:
{disease_entities}

## 응답 형식 (JSON):
{{
    "subspecialty": "subspecialty 코드",
    "disease_entity": "disease entity 코드",
    "confidence": 0.0-1.0 사이의 신뢰도,
    "reasoning": "분류 이유 설명 (한글)",
    "suggested_tags": ["태그1", "태그2"],
    "suggested_modality": "CT/MRI/US/XR 등 또는 null"
}}

JSON만 출력하세요."""


class AIClassifier(BaseClassifier):
    """AI 기반 분류기"""

    def __init__(self, provider: str = "anthropic"):
        """
        Args:
            provider: AI 제공자 ("anthropic" 또는 "openai")
        """
        self.provider = provider
        self.keyword_classifier = KeywordClassifier()  # 폴백용
        self._client = None

    def _get_anthropic_client(self):
        """Anthropic 클라이언트 반환"""
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Anthropic()
            except Exception:
                return None
        return self._client

    def _get_openai_client(self):
        """OpenAI 클라이언트 반환"""
        if self._client is None:
            try:
                import openai
                self._client = openai.OpenAI()
            except Exception:
                return None
        return self._client

    def classify(self, text: str) -> ClassificationResult:
        """AI를 사용하여 텍스트 분류"""
        # Disease entities 문자열 생성
        disease_entities_str = ""
        for subspec, diseases in DISEASE_ENTITIES.items():
            disease_entities_str += f"\n{subspec}: {', '.join(diseases[:10])}..."

        prompt = CLASSIFICATION_PROMPT.format(
            tip_content=text,
            disease_entities=disease_entities_str,
        )

        try:
            if self.provider == "anthropic":
                result = self._classify_with_anthropic(prompt)
            else:
                result = self._classify_with_openai(prompt)

            if result:
                return result
        except Exception as e:
            print(f"AI 분류 실패, 키워드 분류로 대체: {e}")

        # AI 분류 실패 시 키워드 분류로 폴백
        return self.keyword_classifier.classify(text)

    def _classify_with_anthropic(self, prompt: str) -> Optional[ClassificationResult]:
        """Anthropic API 사용"""
        client = self._get_anthropic_client()
        if client is None:
            return None

        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )

        return self._parse_response(response.content[0].text)

    def _classify_with_openai(self, prompt: str) -> Optional[ClassificationResult]:
        """OpenAI API 사용"""
        client = self._get_openai_client()
        if client is None:
            return None

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1024,
        )

        return self._parse_response(response.choices[0].message.content)

    def _parse_response(self, response_text: str) -> Optional[ClassificationResult]:
        """AI 응답 파싱"""
        try:
            # JSON 추출 시도
            response_text = response_text.strip()
            if response_text.startswith("```"):
                # 코드 블록 제거
                lines = response_text.split("\n")
                response_text = "\n".join(lines[1:-1])

            data = json.loads(response_text)

            # Subspecialty 검증
            try:
                subspecialty = Subspecialty(data["subspecialty"])
            except ValueError:
                subspecialty = Subspecialty.UNKNOWN

            # Disease entity 검증
            disease_entity = data.get("disease_entity", "unknown")
            if subspecialty != Subspecialty.UNKNOWN:
                valid_diseases = DISEASE_ENTITIES.get(subspecialty.value, [])
                if disease_entity not in valid_diseases and disease_entity != "unknown":
                    # 가장 유사한 disease entity 찾기
                    disease_entity = self._find_similar_disease(
                        disease_entity, valid_diseases
                    )

            return ClassificationResult(
                subspecialty=subspecialty,
                disease_entity=disease_entity,
                confidence=float(data.get("confidence", 0.9)),
                reasoning=data.get("reasoning"),
                suggested_tags=data.get("suggested_tags", []),
                suggested_modality=data.get("suggested_modality"),
            )
        except (json.JSONDecodeError, KeyError) as e:
            print(f"응답 파싱 실패: {e}")
            return None

    def _find_similar_disease(self, disease: str, valid_diseases: list[str]) -> str:
        """유사한 disease entity 찾기"""
        disease_lower = disease.lower().replace("_", " ").replace("-", " ")

        for valid in valid_diseases:
            valid_lower = valid.lower().replace("_", " ")
            if disease_lower in valid_lower or valid_lower in disease_lower:
                return valid

        return valid_diseases[0] if valid_diseases else "unknown"

    def is_available(self) -> bool:
        """AI API 사용 가능 여부 확인"""
        if self.provider == "anthropic":
            return os.environ.get("ANTHROPIC_API_KEY") is not None
        else:
            return os.environ.get("OPENAI_API_KEY") is not None
