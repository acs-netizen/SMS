"""학습된 기준으로 신규 심사 글을 평가합니다."""
from __future__ import annotations

from typing import Any, Dict

from . import llm
from .config import settings

RESULT_VALUES = ["승인 권장", "조건부 승인", "추가 확인 필요", "반려 권장"]
CONFIDENCE_VALUES = ["높음", "중간", "낮음"]

_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "심사 내용 핵심 요약 (2~4문장)"},
        "result": {
            "type": "string",
            "enum": RESULT_VALUES,
            "description": "학습된 기준에 따른 종합 판단",
        },
        "key_findings": {
            "type": "array",
            "items": {"type": "string"},
            "description": "주요 확인 사항 / 핵심 사실",
        },
        "matched_criteria": {
            "type": "array",
            "items": {"type": "string"},
            "description": "충족하거나 긍정적으로 평가되는 기준",
        },
        "risk_factors": {
            "type": "array",
            "items": {"type": "string"},
            "description": "위험 신호 / 우려 사항",
        },
        "missing_info": {
            "type": "array",
            "items": {"type": "string"},
            "description": "판단을 위해 추가로 필요한 정보",
        },
        "confidence": {
            "type": "string",
            "enum": CONFIDENCE_VALUES,
            "description": "판단 신뢰도",
        },
    },
    "required": [
        "summary",
        "result",
        "key_findings",
        "matched_criteria",
        "risk_factors",
        "missing_info",
        "confidence",
    ],
    "additionalProperties": False,
}

_SYSTEM_TEMPLATE = """\
당신은 고객 심사 분석가입니다. 아래 '심사 기준'은 담당자가 실제 심사에서 적용해 온
기준을 정리한 것입니다. 이 기준을 그대로 적용하여, 사용자가 제시하는 신규 심사 글을
평가하세요.

평가 시 유의사항:
- 반드시 아래 기준에 근거해 판단하고, 기준에 없는 임의 잣대를 만들지 마세요.
- 글에 정보가 부족하면 추측하지 말고 '추가로 필요한 정보'에 명시하세요.
- 심사 유형은 '{screening_type}' 입니다. 이 관점에 맞춰 평가하세요.

=== 심사 기준 ===
{criteria_text}
=== 기준 끝 ===
"""


def analyze(submission_text: str, screening_type: str, criteria_text: str) -> Dict[str, Any]:
    system = _SYSTEM_TEMPLATE.format(
        screening_type=screening_type, criteria_text=criteria_text
    )
    return llm.complete_json(
        system,
        submission_text,
        _SCHEMA,
        model=settings.model,
        thinking=True,
        effort="high",
        max_tokens=8000,
    )
