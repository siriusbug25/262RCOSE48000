"""rules-v3.15: MSR-Screens v3c 남은 미탐 검토(2026-12-09 저녁)에서 나온 일반 수정 4건. 값은 전부 새로 지은 가짜."""
import pytest

from pixelclean.blocks.backmap import spans_to_boxes
from pixelclean.detect.pipeline import detect
from pixelclean.detect.rules.structural import find_structural_candidates
from pixelclean.schema import SECRET_TYPES, Block, TextLine


def masked(text: str) -> list[str]:
    return [text[s.start:s.end] for s in detect([text], mode="full") if s.type in SECRET_TYPES]


def covered(text: str, value: str) -> bool:
    """value의 모든 글자가 가림 스팬 안에 있나 (줄바꿈 글자는 빼고 본다)."""
    a = text.index(value)
    spans = [s for s in detect([text], mode="full") if s.type in SECRET_TYPES]
    return all(any(s.start <= i < s.end for s in spans) for i in range(a, a + len(value)) if text[i] != "\n")


# ---- 1. 따옴표 안 토큰: 안쪽 일부만 잡혔으면 닫는 따옴표까지 (다음 줄 포함) ----
QUOTED = 'config failed: key "Zp4kR8vN2qT6wX9mB3cF7hJ1:ab3-x7q2m9\nk4w8": rejected'


def test_quoted_token_extends_to_closing_quote_across_line():
    assert covered(QUOTED, "Zp4kR8vN2qT6wX9mB3cF7hJ1:ab3-x7q2m9\nk4w8")
    assert not any("rejected" in m for m in masked(QUOTED))


@pytest.mark.parametrize("text", [
    'He said "the build token Zp4kR8vN2qT6wX9mB3cF7hJ1 expired yesterday" in chat',   # 문장 따옴표
    'config failed: key "Zp4kR8vN2qT6wX9mB3cF7hJ1:ab3-x7q2m9 and more',                 # 닫는 따옴표 없음
    'key "Zp4kR8vN2qT6wX9mB3cF7hJ1:ab3\nx7q2m9\nk4w8" two lines down',                  # 다음 줄 하나까지만
])
def test_quoted_token_not_extended(text):
    assert masked(text) == ["Zp4kR8vN2qT6wX9mB3cF7hJ1"]


# ---- 2. 시크릿 키 = 함수('문자열') ----
@pytest.mark.parametrize("text, value", [
    ("client_secret = kdf_wrap('kemubcrdlsbqgbcnnchcrnbsdhuusbssmbhbrejnerds'),",
     "kemubcrdlsbqgbcnnchcrnbsdhuusbssmbhbrejnerds"),   # 소문자뿐 — 엔트로피 후보가 아니다
    ("db_password = encrypt('Tr0ub4dor&3x')", "Tr0ub4dor&3x"),
])
def test_call_literal_masked(text, value):
    assert [text[s.start:s.end] for s in find_structural_candidates(text) if s.rule_id == "struct-call"] == [value]
    assert value in masked(text)


@pytest.mark.parametrize("text", [
    "api_key = os.getenv('PAYMENTS_API_KEY')",          # 환경변수 이름
    "client_secret = config.get('client_secret')",      # 설정 키
    "password = getpass('Enter password: ')",           # 안내 문구
    "token = get_token('svc-account-prod-eu')",         # 단어 사슬 이름
    "secret_key = load_key('/etc/app/secret.key')",     # 경로
    "if db_password == kdf_wrap('Tr0ub4dor&3x'):",  # 해시 결과 비교 — 할당이 아니다
    "digest = kdf_wrap('Tr0ub4dor&3x')",           # 키 이름이 시크릿이 아니다
    "cache_key = make_key('kemubcrdlsbqgbcnnchcrnbsdhuusbss')",   # `key`는 분명한 시크릿 이름이 아니다
    'password = password.encode("latin1")',            # 변수 자신의 메서드 — 인자는 인코딩 이름
    "self.db_password = self.db_password.strip('Zq8!Wv3Lk')",
])
def test_call_literal_not_masked(text):
    assert not any(s.rule_id == "struct-call" for s in find_structural_candidates(text))
    assert masked(text) == []


# ---- 3. name/value 쌍 (k8s env · ECS 작업 정의 · Terraform) ----
@pytest.mark.parametrize("text, value", [
    ('"name": "STRIPE_WEBHOOK_SECRET",\n"value": "QWERTZUIOPASDFGHJKLYXCVBNMQWERTZUIOPLKJH"',
     "QWERTZUIOPASDFGHJKLYXCVBNMQWERTZUIOPLKJH"),       # 대문자뿐 — 엔트로피 후보가 아니다
    ('{"name": "API_TOKEN", "value": "MNBVCXZLKJHGFDSAPOIUYTREWQMNBV"}', "MNBVCXZLKJHGFDSAPOIUYTREWQMNBV"),
    ("- name: DB_PASSWORD\n  value: Hx7#kP2m!qR9", "Hx7#kP2m!qR9"),
    ('name  = "SIGNING_SECRET"\nvalue = "PLMOKNIJBUHVYGCTFXRDZESWAQPLMOKN"', "PLMOKNIJBUHVYGCTFXRDZESWAQPLMOKN"),
])
def test_name_value_masked(text, value):
    assert value in masked(text)


def test_name_value_escaped_quotes():
    text = '"name": "ENCRYPTION_KEY",\n"value": "\\"ZXCVBNMASDFGHJKLQWERTYUIOPZXCVBNM\\""'
    assert any(m.startswith("ZXCVBNMASDFGHJKL") for m in masked(text))


@pytest.mark.parametrize("text", [
    '"name": "LOG_LEVEL",\n"value": "DEBUGVERBOSEMODEENABLEDXYZW"',     # 시크릿 이름이 아니다
    '- name: DB_PASSWORD\n  valueFrom:\n    secretKeyRef:',              # 참조
    '{"name": "API_TOKEN", "value": "$(SHARED_API_TOKEN)"}',             # k8s 변수 참조
    '{"name": "DB_PASSWORD", "value": "${DB_PASSWORD}"}',                # 템플릿
    '"name": "API_TOKEN",\n"description": "x",\n"value": "MNBVCXZLKJHGFDSAPOIUYTREWQ"',   # 바로 다음 줄이 아니다
])
def test_name_value_not_masked(text):
    assert masked(text) == []


# ---- 4. 확인 필요 알림: 시크릿 이름으로 끝나는 키 옆의 긴 토큰, 가림 스팬 없음 ----
def test_review_alert_on_glued_key_name():
    text = "relaykey: 4k9fq27x-81bd-z3m5-q6wn02c7"
    spans = [s for s in detect([text], mode="full") if s.type in SECRET_TYPES]
    assert [(text[s.start:s.end], s.rule_id, s.reason) for s in spans] == \
        [("4k9fq27x-81bd-z3m5-q6wn02c7", "review-keyed", "needs_review")]


def test_review_alert_follows_needs_review_convention():
    """가리되 확인 필요(D3와 같다): 시크릿 타입이라 기본으로 가린다."""
    line = TextLine(text="relaykey: 4k9fq27x-81bd-z3m5-q6wn02c7", box=(0, 0, 370, 18))
    blocks = [Block(lines=[line])]
    boxes = [b for b in spans_to_boxes(blocks, detect(blocks, mode="full"), (400, 40)) if b.reason == "needs_review"]
    assert len(boxes) == 1 and boxes[0].masked_by_default


def test_review_alert_only_in_full_mode():
    assert all(s.rule_id != "review-keyed" for s in detect(["relaykey: 4k9fq27x-81bd-z3m5-q6wn02c7"], mode="rules+struct"))


@pytest.mark.parametrize("text", [
    "sessionid: 4k9fq27x-81bd-z3m5-q6wn02c7",      # 키 이름이 시크릿 이름으로 끝나지 않는다
    "cachekey: user-profile-settings-v2",          # 단어 사슬
    "public_key: 4k9fq27x81bdz3m5q6wn02c7",        # 공개 키
    "hashkey: 4k9fq27x81bdz3m5q6wn02c7",           # 해시 이름
    "relaykey: ${RELAY_KEY_FROM_VAULT}",           # 템플릿
    "relaykey: 4k9fq27x-81bd and the rest",        # 줄 끝까지 값 하나가 아니다
])
def test_review_alert_not_raised(text):
    assert not any(s.rule_id == "review-keyed" for s in detect([text], mode="full"))


def test_review_alert_not_duplicated_when_masked():
    text = 'mytoken = "7Gx2Lq9Vw4Rk8Tz1Mn5Bc3Hd"'   # 엔트로피 + 판별기가 이미 가린다
    spans = [s for s in detect([text], mode="full") if s.type in SECRET_TYPES]
    assert len(spans) == 1 and spans[0].rule_id != "review-keyed"
