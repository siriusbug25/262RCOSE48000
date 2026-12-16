"""rules-v3.14: MSR-Screens v3 미탐 검토(2026-12-09)에서 나온 일반 수정. 값은 전부 새로 지은 가짜."""
import pytest

from pixelclean.detect.pipeline import detect
from pixelclean.schema import SECRET_TYPES


def masked(text: str) -> list[str]:
    return [text[s.start:s.end] for s in detect([text], mode="full") if s.type in SECRET_TYPES]


@pytest.mark.parametrize("text, value", [
    ("I've tried using passwords like 'Fk2$mQ9!zPq8Lw' and it fails", "Fk2$mQ9!zPq8Lw"),   # 문장 연결어 like·are
    ("Server=tcp:db.example.net;Password=[2+Hq3J:eW/[;]oPmk;", "[2+Hq3J:eW/[;]oPmk"),      # ADO.NET 기호 값
    ("SECRET_KEY = 'k2q_#)ra@7)9sdg2yfewdmkdo3)*(1g#u(9qds6%a0!+-26p'", "k2q_#)ra@7)9sdg2yfewdmkdo3)*(1g#u(9qds6%a0!+-26p"),
])
def test_masks(text, value):
    assert any(value[:12] in m for m in masked(text))


def test_base64_ocr_space():
    assert any("Kq7mPz2Wn4xAbCdEf9Gh" in m for m in masked("APP_KEY=base64 :Kq7mPz2Wn4xAbCdEf9Gh/JqRlbkrWUSPVjfbmIWCMzG="))


@pytest.mark.parametrize("text", [
    "token = 'n.lower()'",
    'api_key = "get_key(cfg)"',
    "passwords like these are weak",
    "the passwords are hashed with bcrypt",
    "data = base64 : decode",
])
def test_no_mask(text):
    assert masked(text) == []


def test_regex_literal_after_token_key():
    assert masked("ident_pattern_token = f'([{uni.xid_start}][{uni.xid_continue}]+)|[{uni.xid_start}]'") == []


def test_discord_webhook_token_cut_at_line_end():
    text = "discord_webhook_url: https://discord.com/api/webhooks/839290158482325539/Kq7mPz2Wn4xAbCdEfGhJq"
    # 룰북 API키-공급자형식: `/webhooks/` 뒤 ID와 토큰 전체가 값이다 (v3.16 — 전에는 토큰만 가렸다)
    assert "839290158482325539/Kq7mPz2Wn4xAbCdEfGhJq" in masked(text)


def test_korean_arrow_after_keyword():
    assert masked("비번 바꿨어요 → qwer1234") == ["qwer1234"]
    assert masked("비번 정책 → 8자 이상") == []


def test_answer_line_with_korean_tail_and_not_config_line():
    from pixelclean.detect.rules.structural import find_chat_answer_candidates
    from pixelclean.schema import Block, TextLine
    def blk(lines):
        return [Block(lines=[TextLine(text=t, confidence=0.99, box=(10.0, 10.0 + 30 * i, 300.0, 20.0)) for i, t in enumerate(lines)])]
    found = lambda b: [b[0].text[s.start:s.end] for s in find_chat_answer_candidates(b)]
    assert found(blk(["와이파이 비번 아시는 분?", "qwer1234 이거예요"])) == ["qwer1234"]
    assert found(blk(["DB_PASSWORD=여기에_가짜_비밀번호", "COMMIT_SHA=3f9a0c1e8b7d"])) == []


@pytest.mark.parametrize("text, value", [
    ("비번은 하늘123입니다", "하늘123"), ("비밀번호: 사과나무77!", "사과나무77!"), ("admin / 하늘123", "하늘123"),
    ("the password is 사과나무77!", "사과나무77!"), ("임시 비밀번호는 하늘123로 설정했어요", "하늘123"),
])
def test_hangul_password_in_slot(text, value):
    assert masked(text) == [value]


@pytest.mark.parametrize("text, value", [("pw: 1234", "1234"), ("와이파이 비번은 password 이에요", "password")])
def test_weak_value_in_slot_needs_review(text, value):
    sp = [s for s in detect([text], mode="full") if s.type in SECRET_TYPES]
    assert [text[s.start:s.end] for s in sp] == [value] and sp[0].reason == "needs_review"


@pytest.mark.parametrize("text", ["비밀번호 2024년에 바꿈", "비번 8자리 이상", "비번은 아직 안 정했어요", "비밀번호 변경 3회 실패",
                                  "password: str = None"])
def test_slot_rule_leaves_prose(text):
    assert masked(text) == []
