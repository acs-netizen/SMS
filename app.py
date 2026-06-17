"""봇 실행 진입점 (Socket Mode).

사용법:
    python app.py
"""
from __future__ import annotations

import logging

from slack_bolt.adapter.socket_mode import SocketModeHandler

from src.config import settings
from src.slack_app import create_app


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings.validate(require_slack_app_token=True)

    app = create_app()
    handler = SocketModeHandler(app, settings.slack_app_token)
    logging.getLogger(__name__).info(
        "심사 분석 봇 시작. 감시 채널: %s", ", ".join(settings.screening_channel_ids)
    )
    handler.start()


if __name__ == "__main__":
    main()
