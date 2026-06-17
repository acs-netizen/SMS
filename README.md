# 고객 심사 자동 분석 봇 (SMS)

지정한 Slack 채널의 **고객 심사 글을 자동 감지**하고, 심사 담당자(예: *안대로*)가
실제로 적용해 온 기준을 **학습**한 뒤, 새 심사가 올라오면 그 기준으로 **평가 요약과
결과를 DM 으로** 알려주는 봇입니다.

- 결과 제목에 **`[신규 고객]`** 또는 **`[계약 추가]`** 태그를 붙여 어떤 심사인지 표시합니다.
- 평가 모델은 Claude (`claude-opus-4-8`).

```
새 글 ─▶ 분류(심사 글? 유형?) ─▶ 학습된 기준으로 분석 ─▶ 결과 DM
                                   └ 기준: 담당자 과거 글에서 사전 학습
```

## 구성 요소

| 파일 | 역할 |
|------|------|
| `app.py` | Socket Mode 봇 실행 진입점 |
| `scripts/learn_criteria.py` | 채널 히스토리에서 심사 기준 학습 → `data/criteria.json` |
| `src/classifier.py` | 심사 글 여부 + 신규/계약추가 유형 분류 |
| `src/analyzer.py` | 학습된 기준으로 신규 심사 평가 |
| `src/criteria.py` | 기준 학습/저장/로드 |
| `src/notifier.py` | 평가 결과 Slack 전송 |
| `src/slack_app.py` | 메시지 이벤트 핸들러 |

## 1. 설치

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # 값 채우기
```

## 2. Slack 앱 만들기

1. <https://api.slack.com/apps> → **Create New App** → From scratch.
2. **Socket Mode** 활성화 → App-Level Token 생성(scope `connections:write`) → `SLACK_APP_TOKEN`(xapp-).
3. **OAuth & Permissions → Bot Token Scopes** 에 추가:
   - `channels:history`, `channels:read` (공개 채널)
   - `groups:history`, `groups:read` (비공개 채널인 경우)
   - `chat:write`
   - `users:read`, `users:read.email`
4. **Event Subscriptions** → Subscribe to bot events: `message.channels` (비공개 채널이면 `message.groups` 도).
5. 워크스페이스에 설치 → Bot Token(xoxb-) → `SLACK_BOT_TOKEN`.
6. 감시할 4개 채널에 봇을 **초대**합니다(`/invite @봇이름`). 권한상 채널 멤버여야 글을 읽습니다.

## 3. 심사 기준 학습 (최초 1회, 이후 주기적으로)

```bash
python -m scripts.learn_criteria
```

- 채널 과거 글 + 스레드에서 `REVIEWER_NAMES`(기본 `안대로`)의 판단을 모아
  기준 문서를 만들고 `data/criteria.json` 에 저장합니다.
- 출력된 기준 문서를 검토하세요. 담당자 이름/채널 설정이 맞는지 확인이 중요합니다.
- 기준이 바뀌면 다시 실행하면 갱신됩니다(cron 등으로 주기 실행 권장).

## 4. 봇 실행

```bash
python app.py
```

이후 감시 채널에 새 글이 올라오면 자동으로 분류·분석하여
`NOTIFY_USER_EMAIL`(또는 `NOTIFY_USER_ID`) 사용자에게 결과를 DM 으로 보냅니다.

## 5. 상시 배포 (서버에서 계속 실행)

봇은 떠 있는 동안에만 새 글을 감지합니다. 서버/VM/컨테이너 호스트에 배포해
자동 재시작·주기 재학습까지 설정하는 방법은 **[`deploy/README.md`](deploy/README.md)** 참고.

```bash
# Docker (권장)
cp .env.example .env            # 토큰 등 채우기
docker compose run --rm relearn # 최초 기준 학습
docker compose up -d --build    # 상시 가동(자동 재시작)
```

| 파일 | 역할 |
|------|------|
| `Dockerfile` / `docker-compose.yml` | 봇 이미지 빌드 및 상시 가동(`restart: unless-stopped`) |
| `deploy/systemd/*.service` `*.timer` | 바레메탈 배포용 자동 재시작 + 주기 재학습 |
| `deploy/crontab.example` | cron 기반 주기 재학습 예시 |

## 환경 변수

`.env.example` 참고. 핵심:

| 변수 | 설명 |
|------|------|
| `SCREENING_CHANNEL_IDS` | 감시할 채널 ID(쉼표 구분) |
| `REVIEWER_NAMES` | 기준 작성 담당자 이름(부분 일치) |
| `NOTIFY_USER_EMAIL` / `NOTIFY_USER_ID` | 결과 수신자 |
| `ANTHROPIC_MODEL` | 분석 모델(기본 `claude-opus-4-8`) |
| `CLASSIFIER_MODEL` | 분류 모델(비우면 분석 모델과 동일; 비용 절감 시 `claude-haiku-4-5`) |

## 테스트

```bash
pip install pytest
pytest -q
```

(네트워크/LLM 호출이 필요 없는 순수 함수만 테스트합니다.)

## 동작/제약 메모

- 봇은 **최상위 새 글**만 평가합니다(스레드 답글·봇 메시지·수정 이벤트 제외).
- 처리한 메시지는 메모리에 기록해 중복 평가를 막습니다. **재시작하면 초기화**되므로,
  실행 중 올라온 글만 평가합니다(과거 글 소급 평가는 하지 않음).
- 분류/분석은 Claude 를 호출합니다. 비공개 채널·대량 트래픽에서는 토큰 비용과
  Slack/Anthropic 레이트리밋을 고려하세요.
- 기준이 학습되지 않은 상태면 평가를 건너뛰고 1회 경고 DM 을 보냅니다.
