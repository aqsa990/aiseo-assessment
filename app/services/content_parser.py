from __future__ import annotations
import httpx
from bs4 import BeautifulSoup, Tag


_BOILERPLATE_TAGS = {"nav", "footer", "header", "aside", "script", "style", "noscript"}
_TIMEOUT = 10.0


async def fetch_html(url: str) -> str:
    async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "AEGIS-Scorer/1.0"})
        resp.raise_for_status()
        return resp.text


def strip_boilerplate(soup: BeautifulSoup) -> BeautifulSoup:
    for tag in soup.find_all(_BOILERPLATE_TAGS):
        tag.decompose()
    return soup


def extract_first_paragraph(soup: BeautifulSoup) -> str:
    """Return the text of the first <p> tag, or the first blank-line-separated block."""
    p = soup.find("p")
    if p and isinstance(p, Tag):
        return p.get_text(separator=" ", strip=True)
    # Fallback: plain text split on double newlines
    text = soup.get_text(separator="\n")
    for block in text.split("\n\n"):
        block = block.strip()
        if len(block) > 20:
            return block
    return ""


def get_plain_text(soup: BeautifulSoup) -> str:
    return soup.get_text(separator=" ", strip=True)


def parse_html(raw: str) -> BeautifulSoup:
    return BeautifulSoup(raw, "html.parser")
