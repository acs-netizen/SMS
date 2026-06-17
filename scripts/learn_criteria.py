"""심사 기준 학습 스크립트.

심사 채널의 과거 글에서 담당자(REVIEWER_NAMES)의 판단을 모아
심사 기준 문서를 생성하고 `CRITERIA_PATH` 에 저장합니다.

사용법:
    python -m scripts.learn_criteria
"""
from __future__ import annotations

import logging

from slack_sdk import WebClient

from src import criteria as criteria_mod
from src.config import settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    # Socket Mode 앱 토큰은 학습에 필요 없음
    settings.validate(require_slack_app_token=False)

    client = WebClient(token=settings.slack_bot_token)
    result = criteria_mod.learn_criteria(client, settings)
    criteria_mod.save_criteria(result, settings.criteria_path)

    print(f"\n✅ 기준 학습 완료 ({result['example_count']}건 예시 사용)")
    print(f"   저장 위치: {settings.criteria_path}\n")
    print("=== 학습된 심사 기준 ===\n")
    print(result["criteria_text"])


if __name__ == "__main__":
    main()
