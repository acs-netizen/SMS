"""Slack Bolt 앱: 심사 채널의 새 글을 감지 → 분류 → 분석 → 결과 전송."""
from __future__ import annotations

import logging
import threading
from typing import Optional, Set

from slack_bolt import App

from . import analyzer, classifier, criteria as criteria_mod, notifier, slack_utils
from .config import settings

logger = logging.getLogger(__name__)

# 이미 처리한 메시지 ts (중복 처리 방지). 프로세스 생애주기 동안 메모리에 유지.
_processed_ts: Set[str] = set()
_processed_lock = threading.Lock()
_missing_criteria_warned = False


def _already_processed(ts: str) -> bool:
    with _processed_lock:
        if ts in _processed_ts:
            return True
        _processed_ts.add(ts)
        # 메모리 무한 증가 방지: 오래된 항목 정리
        if len(_processed_ts) > 5000:
            _processed_ts.clear()
            _processed_ts.add(ts)
        return False


def create_app() -> App:
    app = App(token=settings.slack_bot_token)
    notify_target = slack_utils.resolve_notify_channel(
        app.client,
        user_email=settings.notify_user_email,
        user_id=settings.notify_user_id,
    )
    logger.info("결과 전송 대상: %s", notify_target)

    channel_set = set(settings.screening_channel_ids)

    @app.event("message")
    def handle_message(event, client, logger):  # noqa: A002 (bolt 인자명)
        # 심사 채널의 새 최상위 글만 처리
        if event.get("channel") not in channel_set:
            return
        if event.get("bot_id") or event.get("subtype"):
            return
        # 스레드 답글은 무시 (최상위 제출글만 평가)
        if event.get("thread_ts") and event.get("thread_ts") != event.get("ts"):
            return

        text = event.get("text", "")
        ts = event.get("ts", "")
        if not text or not ts or _already_processed(ts):
            return

        try:
            _process_submission(client, event, notify_target)
        except Exception:  # 한 건의 실패가 봇 전체를 죽이지 않도록
            logger.exception("심사 글 처리 중 오류 (ts=%s)", ts)

    return app


def _process_submission(client, event, notify_target: str) -> None:
    global _missing_criteria_warned
    text = event["text"]
    channel_id = event["channel"]
    ts = event["ts"]

    verdict = classifier.classify(text)
    if not verdict.get("is_screening"):
        logger.debug("심사 글 아님 (ts=%s): %s", ts, verdict.get("reason"))
        return

    screening_type = verdict.get("screening_type", classifier.NEW_CUSTOMER)
    if screening_type == classifier.NOT_SCREENING:
        screening_type = classifier.NEW_CUSTOMER

    stored = criteria_mod.load_criteria(settings.criteria_path)
    if not stored or not stored.get("criteria_text"):
        if not _missing_criteria_warned:
            notifier.send_notice(
                client,
                notify_target,
                "⚠️ 심사 기준이 아직 학습되지 않았습니다. "
                "`python -m scripts.learn_criteria` 를 먼저 실행해 주세요. "
                "기준 학습 전까지는 신규 심사 자동 평가가 동작하지 않습니다.",
            )
            _missing_criteria_warned = True
        logger.warning("기준 미학습 — 평가 건너뜀 (ts=%s)", ts)
        return

    evaluation = analyzer.analyze(text, screening_type, stored["criteria_text"])
    link = slack_utils.permalink(client, channel_id, ts)
    notifier.send_evaluation(client, notify_target, screening_type, evaluation, link)
    logger.info(
        "평가 전송 완료 (ts=%s, 유형=%s, 결과=%s)",
        ts,
        screening_type,
        evaluation.get("result"),
    )
