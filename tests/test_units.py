"""네트워크/LLM 호출이 필요 없는 순수 함수 단위 테스트."""
from src import notifier, slack_utils


def test_is_reviewer_partial_case_insensitive():
    names = ["안대로"]
    assert slack_utils.is_reviewer("안대로", names)
    assert slack_utils.is_reviewer("안대로 (대리)", names)
    assert not slack_utils.is_reviewer("홍길동", names)


def test_is_reviewer_multiple_names():
    names = ["안대로", "Andaero"]
    assert slack_utils.is_reviewer("andaero", names)  # 대소문자 무시
    assert not slack_utils.is_reviewer("someone-else", names)


def test_build_message_has_tagged_title_new_customer():
    evaluation = {
        "summary": "신규 거래처 ABC 상사에 대한 심사",
        "result": "승인 권장",
        "key_findings": ["사업자 등록 정상", "최근 3년 흑자"],
        "matched_criteria": ["재무 안정성 충족"],
        "risk_factors": [],
        "missing_info": ["담보 정보 미제공"],
        "confidence": "중간",
    }
    msg = notifier.build_message("신규 고객", evaluation, "https://slack/permalink")
    assert "[신규 고객]" in msg["text"]
    assert "승인 권장" in msg["text"]
    # 헤더 블록 + 본문 섹션
    assert msg["blocks"][0]["type"] == "header"
    body = msg["blocks"][1]["text"]["text"]
    assert "사업자 등록 정상" in body
    assert "담보 정보 미제공" in body
    assert "permalink" in body


def test_build_message_contract_add_tag():
    evaluation = {
        "summary": "기존 고객 한도 증액",
        "result": "조건부 승인",
        "key_findings": [],
        "matched_criteria": [],
        "risk_factors": ["연체 이력 1건"],
        "missing_info": [],
        "confidence": "낮음",
    }
    msg = notifier.build_message("계약 추가", evaluation, "")
    assert "[계약 추가]" in msg["text"]
    assert "조건부 승인" in msg["text"]
