"""rules-v3.16: R3 개발용 검토(2026-12-16)에서 나온 일반 수정. 값은 전부 새로 지은 가짜(R3 값과 다르다)."""
import pytest

from pixelclean.detect.pipeline import detect
from pixelclean.schema import SECRET_TYPES, Block, TextLine


def masked(blocks) -> list[str]:
    return [b.text[s.start:s.end] if isinstance(b, Block) else b[s.start:s.end]
            for s in detect(blocks, mode="full") if s.type in SECRET_TYPES for b in [blocks[s.block]]]


def blk(rows, x=10.0, w=600.0, h=20.0):
    """rows: 문자열 또는 (문자열, x, 폭) — 한 블록 안 줄들"""
    lines = []
    for i, r in enumerate(rows):
        t, xx, ww = (r, x, w) if isinstance(r, str) else r
        lines.append(TextLine(text=t, confidence=0.99, box=(xx, 10.0 + 30 * i, ww, h)))
    return [Block(lines=lines)]


# 비밀번호 후보 생성 — 룰북 비밀번호-자리·채팅·PIN
@pytest.mark.parametrize("text, value", [
    ("DB 비밀번호: 바다고래77", "바다고래77"),                              # 한글 비밀번호 값
    ("CREATE USER app_rw WITH PASSWORD 'Lq8#vT2m!Rz';", "Lq8#vT2m!Rz"),     # SQL 따옴표 값
    ("The password for the staging box is Wv7!kP3q#Zt9", "Wv7!kP3q#Zt9"),   # 문장형
    ("userPin := 482913", "482913"),                                        # camelCase PIN, :=
    ("Set-Cookie: sessionid=q7Wm2Kx9Pz4Lr8Tn3Vb6; Path=/; HttpOnly", "q7Wm2Kx9Pz4Lr8Tn3Vb6"),
])
def test_password_candidates(text, value):
    assert any(value in m for m in masked([text]))


def test_chat_answer_lead_in_and_case_note():
    b = blk(["can someone share the vpn password?", "here: Tz4!mQ8#wLp2 (case sensitive)"])
    assert any("Tz4!mQ8#wLp2" in m for m in masked(b))


def test_echo_password_variable():
    b = blk(["$ echo $DB_PASSWORD", "Rk5mW2qZ8xLp"])
    assert any("Rk5mW2qZ8xLp" in m for m in masked(b))


@pytest.mark.parametrize("text", [
    "postgres://postgres:postgres@localhost:5432/app_dev",   # D2 로컬·예시 접속 문자열
    "the password must be at least 8 characters",
    "회의 시작 9:13",
])
def test_no_mask(text):
    assert masked([text]) == []


# 줄바꿈 — 값 머리가 윗줄 끝에 남은 경우
def test_telegram_bot_id_head_on_upper_line():
    b = blk(["$ curl -s https://api.telegram.org/bot58213", "40671: AAFq8mZ2kW9xLp4Tn7Rb3Vc6Yd1Hs5Jg0Ue/getMe"])
    got = masked(b)
    assert any("58213" in m for m in got) and any("AAFq8mZ2kW9xLp4Tn7Rb3Vc6Yd1Hs5Jg0Ue" in m for m in got)


def test_plain_url_path_tail_is_not_value_head():
    b = blk(["see https://shop.example.net/v2/orders/48213", "Kq7mPz2Wn4xAbCdEfGhJqRs is the build id"])
    assert not any("48213" in m for m in masked(b))


def test_share_link_doc_id_not_masked_as_head():
    b = blk(["https://docs.google.com/document/d/1Hq8Zr2", "Kx9mW4pLt7Vb3Nc6Yd5Fs0Ja/edit"])
    assert not any("1Hq8Zr2" in m for m in masked(b))
