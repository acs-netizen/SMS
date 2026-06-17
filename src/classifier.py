"""새 메시지가 '심사 제출글'인지 판별하고, 신규 고객 / 계약 추가 유형을 분류합니다."""
from __future__ import annotations

from typing import Any, Dict

from . import llm
from .config import settings

NEW_CUSTOMER = "신규 고객"
CONTRACT_ADD = "계약 추가"
NOT_SCREENING = "해당없음"

_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "is_screening": {
            "type": "boolean",
            "description": "이 메시지가 고객 심사를 요청/제출하는 글이면 true",
        },
        "screening_type": {
            "type": "string",
            "enum": [NEW_CUSTOMER, CONTRACT_ADD, NOT_SCREENING],
            "description": "신규 고객 심사인지, 기존 고객의 계약 추가 심사인지. 심사가 아니면 해당없음.",
        },
        "reason": {"type": "string", "description": "판단 근거를 한 문장으로"},
    },
    "required": ["is_screening", "screening_type", "reason"],
    "additionalProperties": False,
}

_SYSTEM = """\
당신은 고객 심사 채널의 메시지를 분류하는 도우미입니다.
주어진 메시지가 '고객 심사를 올린 글'인지 판단하세요.

- 새 고객/거래처를 심사해 달라는 글, 또는 심사에 필요한 정보(사업자 정보, 거래 조건,
  한도, 재무 등)를 담은 제출글이면 is_screening = true 입니다.
- 단순 잡담, 질문, 공지, 일정 조율, 이미 끝난 심사에 대한 후속 코멘트 등은
  is_screening = false 입니다.

is_screening 이 true 일 때 유형을 분류하세요:
- "신규 고객": 처음 거래하는 신규 고객/거래처에 대한 심사
- "계약 추가": 이미 거래 중인 기존 고객의 계약/한도/품목 추가에 대한 심사
유형이 모호하면 글의 표현(신규/추가/증액 등)으로 가장 가까운 쪽을 고르세요.
"""


def classify(message_text: str) -> Dict[str, Any]:
    """반환: {is_screening, screening_type, reason}."""
    if not message_text or not message_text.strip():
        return {"is_screening": False, "screening_type": NOT_SCREENING, "reason": "빈 메시지"}
    return llm.complete_json(
        _SYSTEM,
        message_text,
        _SCHEMA,
        model=settings.classifier_model,
        thinking=False,
        effort="low",
        max_tokens=1000,
    )
