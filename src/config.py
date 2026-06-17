"""환경 변수 기반 설정.

`.env` 파일이 있으면 자동으로 읽어 들입니다 (python-dotenv).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv 미설치 시에도 환경변수만으로 동작
    pass


def _split(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    slack_bot_token: str
    slack_app_token: str
    screening_channel_ids: List[str]
    reviewer_names: List[str]
    notify_user_email: str
    notify_user_id: str
    anthropic_api_key: str
    model: str
    classifier_model: str
    criteria_history_limit: int
    criteria_path: str

    @staticmethod
    def load() -> "Settings":
        model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-8").strip()
        classifier_model = os.environ.get("CLASSIFIER_MODEL", "").strip() or model
        return Settings(
            slack_bot_token=os.environ.get("SLACK_BOT_TOKEN", "").strip(),
            slack_app_token=os.environ.get("SLACK_APP_TOKEN", "").strip(),
            screening_channel_ids=_split(os.environ.get("SCREENING_CHANNEL_IDS", "")),
            reviewer_names=_split(os.environ.get("REVIEWER_NAMES", "안대로")),
            notify_user_email=os.environ.get("NOTIFY_USER_EMAIL", "").strip(),
            notify_user_id=os.environ.get("NOTIFY_USER_ID", "").strip(),
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
            model=model,
            classifier_model=classifier_model,
            criteria_history_limit=int(os.environ.get("CRITERIA_HISTORY_LIMIT", "300")),
            criteria_path=os.environ.get("CRITERIA_PATH", "data/criteria.json").strip(),
        )

    def validate(self, *, require_slack_app_token: bool = True) -> None:
        """필수 값이 비어 있으면 명확한 오류를 던집니다."""
        missing: List[str] = []
        if not self.slack_bot_token:
            missing.append("SLACK_BOT_TOKEN")
        if require_slack_app_token and not self.slack_app_token:
            missing.append("SLACK_APP_TOKEN")
        if not self.anthropic_api_key:
            missing.append("ANTHROPIC_API_KEY")
        if not self.screening_channel_ids:
            missing.append("SCREENING_CHANNEL_IDS")
        if not self.notify_user_email and not self.notify_user_id:
            missing.append("NOTIFY_USER_EMAIL 또는 NOTIFY_USER_ID")
        if missing:
            raise RuntimeError(
                "필수 설정이 비어 있습니다: " + ", ".join(missing) + ". .env 파일을 확인하세요."
            )


settings = Settings.load()
