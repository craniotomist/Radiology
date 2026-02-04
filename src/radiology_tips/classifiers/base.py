"""분류기 기본 클래스"""

from abc import ABC, abstractmethod

from ..models import ClassificationResult


class BaseClassifier(ABC):
    """분류기 추상 기본 클래스"""

    @abstractmethod
    def classify(self, text: str) -> ClassificationResult:
        """텍스트를 분류하여 subspecialty와 disease entity를 반환"""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """분류기 사용 가능 여부"""
        pass
