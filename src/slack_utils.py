"""Slack Web API 보조 함수 (사용자 이름 캐시, 히스토리 조회 등)."""
from __future__ import annotations

import logging
from typing import Dict, List, Optional

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

logger = logging.getLogger(__name__)

_user_name_cache: Dict[str, str] = {}


def user_display_name(client: WebClient, user_id: str) -> str:
    """사용자의 표시이름(없으면 실명)을 반환. 결과는 캐시됩니다."""
    if not user_id:
        return ""
    if user_id in _user_name_cache:
        return _user_name_cache[user_id]
    name = user_id
    try:
        info = client.users_info(user=user_id)
        profile = info["user"].get("profile", {})
        name = (
            profile.get("display_name")
            or profile.get("real_name")
            or info["user"].get("name")
            or user_id
        )
    except SlackApiError as exc:
        logger.warning("users_info 실패 (%s): %s", user_id, exc)
    _user_name_cache[user_id] = name
    return name


def is_reviewer(name: str, reviewer_names: List[str]) -> bool:
    """표시이름이 심사 담당자 목록과 (부분, 대소문자 무시) 일치하는지."""
    lowered = name.lower()
    return any(rn.lower() in lowered for rn in reviewer_names if rn)


def fetch_channel_messages(
    client: WebClient, channel_id: str, limit: int
) -> List[dict]:
    """채널의 최상위 메시지를 최신순으로 최대 limit 개 가져옵니다 (페이지네이션)."""
    messages: List[dict] = []
    cursor: Optional[str] = None
    while len(messages) < limit:
        try:
            resp = client.conversations_history(
                channel=channel_id,
                limit=min(200, limit - len(messages)),
                cursor=cursor,
            )
        except SlackApiError as exc:
            logger.error("conversations_history 실패 (%s): %s", channel_id, exc)
            break
        messages.extend(resp.get("messages", []))
        cursor = resp.get("response_metadata", {}).get("next_cursor")
        if not cursor:
            break
    return messages[:limit]


def fetch_thread_replies(client: WebClient, channel_id: str, thread_ts: str) -> List[dict]:
    try:
        resp = client.conversations_replies(channel=channel_id, ts=thread_ts, limit=200)
        return resp.get("messages", [])
    except SlackApiError as exc:
        logger.warning("conversations_replies 실패 (%s/%s): %s", channel_id, thread_ts, exc)
        return []


def permalink(client: WebClient, channel_id: str, message_ts: str) -> str:
    try:
        resp = client.chat_getPermalink(channel=channel_id, message_ts=message_ts)
        return resp.get("permalink", "")
    except SlackApiError:
        return ""


def resolve_notify_channel(
    client: WebClient, *, user_email: str = "", user_id: str = ""
) -> str:
    """결과를 보낼 대상(사용자) ID 를 확정합니다. chat.postMessage 의 channel 로 사용."""
    if user_id:
        return user_id
    if user_email:
        try:
            resp = client.users_lookupByEmail(email=user_email)
            return resp["user"]["id"]
        except SlackApiError as exc:
            raise RuntimeError(
                f"이메일로 사용자를 찾지 못했습니다 ({user_email}): {exc}"
            ) from exc
    raise RuntimeError("NOTIFY_USER_EMAIL 또는 NOTIFY_USER_ID 가 필요합니다.")
