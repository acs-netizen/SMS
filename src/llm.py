"""Claude(Anthropic) 호출 래퍼.

- `complete_text`: 일반 텍스트 응답
- `complete_json`: JSON 스키마로 제약된 구조화 출력

분석처럼 복잡한 작업에는 adaptive thinking 을 기본 사용합니다.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

import anthropic

from .config import settings

logger = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _extract_text(response: anthropic.types.Message) -> str:
    for block in response.content:
        if block.type == "text":
            return block.text
    return ""


def complete_text(
    system: str,
    user: str,
    *,
    model: Optional[str] = None,
    thinking: bool = True,
    effort: str = "high",
    max_tokens: int = 8000,
) -> str:
    response = _client.messages.create(
        model=model or settings.model,
        max_tokens=max_tokens,
        system=system,
        thinking={"type": "adaptive"} if thinking else {"type": "disabled"},
        output_config={"effort": effort},
        messages=[{"role": "user", "content": user}],
    )
    return _extract_text(response)


def complete_json(
    system: str,
    user: str,
    schema: Dict[str, Any],
    *,
    model: Optional[str] = None,
    thinking: bool = False,
    effort: str = "medium",
    max_tokens: int = 8000,
) -> Dict[str, Any]:
    """`schema`(JSON Schema)에 맞는 dict 를 반환합니다."""
    response = _client.messages.create(
        model=model or settings.model,
        max_tokens=max_tokens,
        system=system,
        thinking={"type": "adaptive"} if thinking else {"type": "disabled"},
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": schema},
        },
        messages=[{"role": "user", "content": user}],
    )
    text = _extract_text(response)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        logger.error("구조화 출력 파싱 실패: %s", text[:500])
        raise
