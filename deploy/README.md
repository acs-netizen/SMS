# 배포 가이드

봇은 **상시 떠 있어야** 새 심사 글을 감지합니다(Socket Mode). 아래 두 방식 중
하나로 서버/VM/컨테이너 호스트에 배포하세요. 어느 쪽이든 비밀값은 `.env` 에만 두고
git 에 올리지 않습니다.

> 사전 준비: README 의 "2. Slack 앱 만들기"를 끝내고 토큰 2개(`xoxb-`, `xapp-`)를
> 발급해 두세요. 봇을 4개 채널에 초대하는 것도 잊지 마세요.

---

## 방식 A — Docker (권장)

```bash
# 1) 코드 배치 + 비밀값 작성
git clone <repo> /opt/sms && cd /opt/sms
cp .env.example .env        # SLACK_BOT_TOKEN/SLACK_APP_TOKEN/ANTHROPIC_API_KEY 등 채우기

# 2) 최초 기준 학습 (출력된 기준 문서를 한번 검토)
docker compose run --rm relearn

# 3) 봇 상시 가동 (자동 재시작)
docker compose up -d --build

# 로그 확인 / 중지
docker compose logs -f bot
docker compose down
```

- `restart: unless-stopped` 로 컨테이너·호스트 재시작 시 자동 복구됩니다.
- 학습된 기준은 `./data` 볼륨에 보존되어 재시작해도 유지됩니다.
- **주기 재학습**: 호스트 cron 에 등록 (`deploy/crontab.example` 참고)
  ```
  0 3 * * 1 cd /opt/sms && docker compose run --rm relearn >> /var/log/sms-relearn.log 2>&1
  ```

---

## 방식 B — 바레메탈 + systemd

```bash
# 1) 코드 배치
sudo git clone <repo> /opt/sms && cd /opt/sms
sudo useradd --system --home /opt/sms sms || true
python3 -m venv /opt/sms/.venv
/opt/sms/.venv/bin/pip install -r requirements.txt

# 2) 비밀값 작성 + 권한
sudo cp .env.example .env   # 값 채우기
sudo chown -R sms:sms /opt/sms

# 3) 최초 기준 학습
sudo -u sms /opt/sms/.venv/bin/python -m scripts.learn_criteria

# 4) 봇 서비스 등록 (자동 재시작)
sudo cp deploy/systemd/sms-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sms-bot.service
sudo systemctl status sms-bot.service
journalctl -u sms-bot.service -f      # 로그

# 5) 주기 재학습 타이머 (매주 월 03:00)
sudo cp deploy/systemd/sms-relearn.service /etc/systemd/system/
sudo cp deploy/systemd/sms-relearn.timer   /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sms-relearn.timer
systemctl list-timers sms-relearn.timer
```

- `Restart=always` 로 크래시·재부팅 시 자동 복구됩니다.
- 재학습 주기는 `sms-relearn.timer` 의 `OnCalendar` 값을 바꿔 조정합니다.

---

## 메모

- 봇은 **실행 중에 올라온** 새 글만 평가합니다(재시작 시 과거 글 소급 평가 없음).
  배포로 상시 가동하면 이 공백이 사라집니다.
- 기준을 바꾸고 싶으면 재학습을 다시 돌리면 갱신됩니다. 봇 재시작은 필요 없습니다
  (다음 평가부터 새 기준 적용).
- 비밀값이 노출됐다면 Slack 앱 관리자에서 토큰을 즉시 재발급하세요.
