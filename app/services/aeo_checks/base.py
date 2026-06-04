from __future__ import annotations
from abc import ABC, abstractmethod
from bs4 import BeautifulSoup
from app.models.schemas import CheckResult


class BaseCheck(ABC):
    check_id: str
    name: str
    max_score: int

    @abstractmethod
    def run(self, soup: BeautifulSoup, plain_text: str) -> CheckResult:
        ...
