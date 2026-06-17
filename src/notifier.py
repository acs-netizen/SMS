"""평가 결과를 사용자에게 Slack DM 으로 전송합니다.

제목에 "[신규 고객]" 또는 "[계약 추가]" 태그를 붙여 어떤 심사인지 알립니다.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

logger = logging.getLogger(__name__)

_RESULT_EMOJI = {
    "승인 권장": "🟢",
    "조건부 승인": "🟡",
    "추가 확인 필요": "🟠",
    "반려 권장": "🔴",
}


def _bullets(title: str, items: List[str]) -> str:
    if not items:
        return ""
    body = "\n".join(f"• {item}" for item in items)
    return f"*{title}*\n{body}"


def build_message(
    screening_type: str, evaluation: Dict[str, Any], permalink: str
) -> Dict[str, Any]:
    """Slack chat.postMessage 용 text/blocks 를 생성합니다."""
    result = evaluation.get("result", "")
    emoji = _RESULT_EMOJI.get(result, "⚪")
    title = f"[{screening_type}] 심사 평가 결과 — {emoji} {result}"

    sections: List[str] = [
        f"*요약*\n{evaluation.get('summary', '')}",
        _bullets("주요 확인 사항", evaluation.get("key_findings", [])),
        _bullets("충족/긍정 요소", evaluation.get("matched_criteria", [])),
        _bullets("위험 신호", evaluation.get("risk_factors", [])),
        _bullets("추가 필요 정보", evaluation.get("missing_info", [])),
        f"*판단 신뢰도*: {evaluation.get('confidence', '')}",
    ]
    if permalink:
        sections.append(f"원본 글: <{permalink}|심사 글 바로가기>")

    body = "\n\n".join(s for s in sections if s)

    blocks: List[Dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": title, "emoji": True}},
        {"type": "section", "text": {"type": "mrkdwn", "text": body}},
    ]
    return {"text": title, "blocks": blocks}


def send_evaluation(
    client: WebClient,
    target: str,
    screening_type: str,
    evaluation: Dict[str, Any],
    permalink: str = "",
) -> None:
    payload = build_message(screening_type, evaluation, permalink)
    try:
        client.chat_postMessage(channel=target, **payload)
    except SlackApiError as exc:
        logger.error("결과 전송 실패 (%s): %s", target, exc)
        raise


def send_notice(client: WebClient, target: str, text: str) -> None:
    """간단한 알림(예: 기준 미학습 경고)을 전송합니다."""
    try:
        client.chat_postMessage(channel=target, text=text)
    except SlackApiError as exc:
        logger.warning("알림 전송 실패 (%s): %s", target, exc)
