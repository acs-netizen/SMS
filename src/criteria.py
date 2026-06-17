"""심사 기준 학습 / 저장 / 로드.

학습 방식:
1. 각 심사 채널의 과거 글을 가져온다.
2. (가능하면) 글의 스레드 답글을 함께 모아, 심사 담당자(REVIEWER_NAMES)가 남긴
   판단/코멘트를 추출한다.
3. "심사 제출글 → 담당자 판단" 예시들을 Claude 에게 주고, 담당자가 적용하는
   심사 기준을 하나의 기준 문서로 정리한다.
4. 결과(기준 문서 + 메타데이터)를 JSON 으로 저장한다.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from slack_sdk import WebClient

from . import llm, slack_utils
from .config import Settings

logger = logging.getLogger(__name__)

# 한 예시(제출글+담당자 코멘트)에서 사용할 최대 글자 수 — 토큰 폭주 방지
_MAX_CHARS_PER_EXAMPLE = 4000
_MAX_EXAMPLES = 80


def _collect_examples(client: WebClient, settings: Settings) -> List[Dict[str, str]]:
    """채널들에서 (심사 제출글, 담당자 코멘트) 예시 목록을 수집합니다."""
    examples: List[Dict[str, str]] = []
    for channel_id in settings.screening_channel_ids:
        messages = slack_utils.fetch_channel_messages(
            client, channel_id, settings.criteria_history_limit
        )
        for msg in messages:
            if msg.get("subtype") or not msg.get("text"):
                continue
            ts = msg.get("ts", "")
            submission = msg["text"][:_MAX_CHARS_PER_EXAMPLE]

            reviewer_comments: List[str] = []
            # 스레드가 있으면 담당자 답글을 모은다.
            if msg.get("reply_count"):
                replies = slack_utils.fetch_thread_replies(client, channel_id, ts)
                for reply in replies:
                    if reply.get("ts") == ts:
                        continue
                    name = slack_utils.user_display_name(client, reply.get("user", ""))
                    if slack_utils.is_reviewer(name, settings.reviewer_names):
                        reviewer_comments.append(reply.get("text", ""))

            # 최상위 글 자체가 담당자 글이면 기준/판단 텍스트로 사용
            author = slack_utils.user_display_name(client, msg.get("user", ""))
            authored_by_reviewer = slack_utils.is_reviewer(author, settings.reviewer_names)

            if reviewer_comments or authored_by_reviewer:
                examples.append(
                    {
                        "channel": channel_id,
                        "submission": submission,
                        "reviewer_comment": "\n".join(reviewer_comments)[
                            :_MAX_CHARS_PER_EXAMPLE
                        ],
                        "authored_by_reviewer": authored_by_reviewer,
                    }
                )
            if len(examples) >= _MAX_EXAMPLES:
                return examples
    return examples


_SYSTEM_PROMPT = """\
당신은 신용/계약 심사 운영을 돕는 분석가입니다. 아래는 한 회사의 고객 심사 채널에서
심사 담당자가 실제로 작성한 심사 글과 판단 코멘트 모음입니다.

당신의 임무는 이 자료에서 담당자가 **암묵적으로 적용하는 심사 기준**을 추출하여,
앞으로 올라올 신규 심사를 동일한 기준으로 평가할 수 있도록 명확한 기준 문서를
한국어로 작성하는 것입니다.

기준 문서에는 다음을 포함하세요(자료에서 근거가 보이는 항목만):
- 승인 / 조건부 승인 / 추가 확인 / 반려를 가르는 판단 요소
- 반복적으로 확인하는 항목(예: 사업자 정보, 재무, 거래 이력, 담보/보증, 한도 등)
- 위험 신호(red flag)와 가점 요소
- "신규 고객"과 "계약 추가" 심사에서 보는 관점의 차이(자료에 나타난다면)

자료에 없는 내용을 지어내지 말고, 근거가 약한 부분은 그렇게 표시하세요.
"""


def learn_criteria(client: WebClient, settings: Settings) -> Dict[str, Any]:
    """채널 히스토리를 학습하여 기준 문서를 생성하고 반환합니다."""
    examples = _collect_examples(client, settings)
    if not examples:
        raise RuntimeError(
            "심사 담당자의 글/코멘트를 찾지 못했습니다. "
            "REVIEWER_NAMES 와 채널 ID, 봇 권한(history)을 확인하세요."
        )

    logger.info("학습 예시 %d건 수집 완료. Claude 로 기준을 정리합니다.", len(examples))

    rendered = []
    for i, ex in enumerate(examples, 1):
        block = [f"### 예시 {i} (채널 {ex['channel']})"]
        if ex["authored_by_reviewer"]:
            block.append("[담당자가 직접 작성한 심사 글]")
        block.append("제출/내용:\n" + ex["submission"])
        if ex["reviewer_comment"]:
            block.append("담당자 판단/코멘트:\n" + ex["reviewer_comment"])
        rendered.append("\n".join(block))
    user_content = "\n\n".join(rendered)

    criteria_text = llm.complete_text(
        _SYSTEM_PROMPT,
        user_content,
        model=settings.model,
        thinking=True,
        effort="high",
        max_tokens=8000,
    )

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": settings.model,
        "reviewer_names": settings.reviewer_names,
        "channel_ids": settings.screening_channel_ids,
        "example_count": len(examples),
        "criteria_text": criteria_text,
    }
    return result


def save_criteria(criteria: Dict[str, Any], path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(criteria, fh, ensure_ascii=False, indent=2)


def load_criteria(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)
