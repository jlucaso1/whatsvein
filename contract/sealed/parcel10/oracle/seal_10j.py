#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10j fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(mobile/registration_wire/response.rs, src/upload.rs,
src/mediaconn.rs, wacore/src/history_sync.rs,
wacore/src/store/signal_cache.rs, waproto HistorySync shapes).
The oracle was read, not executed. Expected values are computed
here from those rules, independently of the candidate. Run after
seal.py, seal10b.py, seal_10e.py, seal_10f.py and seal_10g.py;
idempotent (10j checks are stripped and re-added).
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


# --- JSON value model (serde_json semantics) ---

class RawNum(str):
    pass


def parse_json(text):
    def hook(pairs):
        out = {}
        for key, value in pairs:
            out[key] = value
        return {key: out[key] for key in sorted(out)}
    return json.loads(text, object_pairs_hook=hook,
                      parse_int=RawNum, parse_float=RawNum)


def render_json(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, RawNum):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False,
                          separators=(",", ":"))
    if isinstance(value, list):
        return "[" + ",".join(render_json(v) for v in value) + "]"
    return "{" + ",".join(
        json.dumps(k, ensure_ascii=False) + ":" + render_json(v)
        for k, v in value.items()) + "}"


def json_fixture():
    inputs = [
        "null", "true", "false", "0", "-0", "123", "-9223372036854775808",
        "18446744073709551615", "1.5", "-2.5e10", "1E+2", '""',
        '"hello"', '"a\\nb\\t\\"q\\"\\\\/"', '"\\u00e9\\u4e2d"',
        '"\\ud83d\\ude00"', '"\\u0001\\u001f"', "[]", "[1,2,3]",
        "[[[]]]", "{}", '{"a":1}', '{"b":2,"a":1}',
        '{"a":{"k":1,"k":2}}', '{"z":[true,null],"a":"x"}',
        '  {  "a"  :  [ 1 , 2 ]  }  ', '["\\u0041\\u00df"]',
        '{"":"empty key"}', "[0.1,2e-3,-4E5]",
        '"' + "x" * 40 + '"',
        "[" + ",".join(str(i) for i in range(20)) + "]",
    ]
    cases = [{"input": text, "want": render_json(parse_json(text))}
             for text in inputs]
    invalid = [
        "", " ", "{", "[", "[1,]", '{"a":}', '{"a":1,}', "{a:1}",
        "'single'", "01", "+1", ".5", "1.", "1e", "1e+", "-",
        "tru", "nul", "truex", "[1] [2]", '{"a":1} garbage',
        '"unterminated', '"bad\\x"', '"\\u00zz"', '"\\ud83d"',
        '"\\ude00"', '"\\ud83d\\u0041"', '"raw\tcontrol"',
        "[}", "{]", "NaN", "Infinity", "0x10", "1_000",
        "[" * 140 + "]" * 140,
    ]
    numbers = [
        "0", "1", "-1", "9223372036854775807", "9223372036854775808",
        "-9223372036854775808", "-9223372036854775809",
        "18446744073709551615", "18446744073709551616",
        "1.0", "1e3", "-0", "9007199254740993",
    ]
    num_cases = []
    for raw in numbers:
        integer = re.fullmatch(r"-?\d+", raw) is not None and raw != "-0"
        value = int(raw) if integer else None
        as_i64 = value if integer and -2**63 <= value < 2**63 else None
        as_u64 = value if integer and 0 <= value < 2**64 else None
        num_cases.append({"raw": raw, "i64": as_i64, "u64": as_u64})
    return {"render": cases, "invalid": invalid, "numbers": num_cases}


# --- Registration response model ---

def wait_value(value):
    if value is None:
        return None
    if isinstance(value, RawNum):
        if not re.fullmatch(r"-?\d+", value):
            raise ValueError("wait hint")
        seconds = int(value)
        if not -2**63 <= seconds < 2**63:
            raise ValueError("wait hint")
        return seconds
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value):
        seconds = int(value)
        if not -2**63 <= seconds < 2**63:
            raise ValueError("wait hint")
        return seconds
    raise ValueError("wait hint")


def reg_decision(status, reason, pending, blocked, challenge, login,
                 paa, endpoint):
    reason = reason or ""
    if blocked or (endpoint == "Consent" and reason == "blocked") or \
            reason in ("underage_blocked", "impossible_blocked",
                       "parent_blocked"):
        return "Blocked"
    consent = None
    if reason in ("consent_minor", "consent_parent_linking_ineligible",
                  "consent_parent_linking_already_registered") or \
            pending in ("youth_consent", "parent_verification"):
        consent = "ParentOrGuardian"
    elif pending == "dob":
        consent = "DateOfBirth"
    elif pending == "app_store_age":
        consent = "AppStoreAge"
    elif pending is not None and reason == "consent":
        consent = "Unrecognized"
    elif pending is None and reason == "consent":
        consent = "Unspecified"
    if consent:
        return f"ConsentRequired:{consent}"
    if pending is not None or (endpoint == "Consent" and paa):
        return "RequiredInput"
    if challenge:
        return "ChallengeRequired"
    if reason.lower() in ("2fa_required", "security_code",
                          "two_factor_required"):
        return "PinRequired"
    rate = ("too_recent", "too_many", "too_many_guesses",
            "too_many_all_methods")
    if reason.lower() in rate or (status or "").lower() in rate:
        return "RateLimited"
    if reason.lower() == "no_routes" or \
            (status or "").lower() == "no_routes":
        return "NoRoute"
    success = status in ("ok", "sent", "verified")
    if success and reason:
        return "Unknown"
    if success:
        if endpoint == "Code":
            return "CodeSent"
        if endpoint in ("Register", "Challenge", "Security"):
            return "Registered"
        if endpoint == "Exist":
            return "AccountRecognized" if status == "ok" else "Unknown"
        if endpoint == "Consent":
            return "Registered" if status == "ok" and login else "Unknown"
    if endpoint == "Exist" and reason == "incorrect":
        return "AccountKeysDiffer"
    return "Rejected" if status == "fail" else "Unknown"


def opt(value):
    return "<none>" if value is None else str(value)


def reg_summary(text, endpoint):
    pairs = json.loads(text, object_pairs_hook=lambda p: p,
                       parse_int=RawNum, parse_float=RawNum)
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("InvalidJson")
        obj[key] = value

    def take_string(key):
        value = obj.pop(key, None)
        if value is None or isinstance(value, str):
            return value
        raise ValueError(f"InvalidResponseField:{key}")

    status = take_string("status")
    reason = take_string("reason")
    pending = take_string("pending")
    login_raw = obj.pop("login", None)
    if login_raw is None:
        login = None
    elif isinstance(login_raw, str):
        if not login_raw.isdigit() or len(login_raw) > 20:
            raise ValueError("InvalidResponseField:login")
        login = login_raw
    elif isinstance(login_raw, RawNum) and \
            re.fullmatch(r"\d+", login_raw) and \
            int(login_raw) < 2**64:
        login = str(login_raw)
    else:
        raise ValueError("InvalidResponseField:login")

    def challenge(key):
        value = take_string(key)
        if not value:
            return None
        padded = value + "=" * (-len(value) % 4)
        for altchars in (None, b"-_"):
            try:
                return base64.b64decode(padded, altchars=altchars,
                                        validate=True)
            except Exception:
                continue
        raise ValueError("InvalidChallenge")

    image = challenge("image_blob")
    audio = challenge("audio_blob")
    waits = {}
    for key in sorted(k for k in obj if k.endswith("_wait")):
        seconds = wait_value(obj.pop(key))
        if seconds is not None:
            waits[key] = seconds
    retry = wait_value(obj.pop("retry_after")) \
        if "retry_after" in obj else None
    code_length = wait_value(obj.pop("length")) \
        if "length" in obj else None
    code_length = code_length if code_length and code_length > 0 \
        else None
    if code_length is not None and code_length > 255:
        raise ValueError("InvalidResponseField:delivery hint")
    timeout = wait_value(obj.pop("flash_timeout")) \
        if "flash_timeout" in obj else None
    timeout = timeout if timeout and timeout > 0 else None
    if timeout is not None and timeout > 2**32 - 1:
        raise ValueError("InvalidResponseField:delivery hint")
    hints = {}
    for key, name, limit in (("cli_filter", "filter", 128),
                             ("cli_prefix", "prefix", 64),
                             ("cli_cc", "cc", 64)):
        value = take_string(key)
        hints[name] = value or None
        if hints[name] and (len(hints[name]) > limit or
                            any(ord(c) < 32 or ord(c) == 127
                                for c in hints[name])):
            raise ValueError("InvalidResponseField:delivery hint")
    if code_length is not None and not 1 <= code_length <= 32:
        raise ValueError("InvalidResponseField:delivery hint")
    has_hints = any([code_length, timeout, hints["filter"],
                     hints["prefix"], hints["cc"]])
    blocked_raw = obj.get("custom_block_screen")
    if blocked_raw is None or blocked_raw is False:
        blocked = False
    elif blocked_raw is True or isinstance(blocked_raw, dict) or \
            isinstance(blocked_raw, list) and False:
        blocked = True
    elif isinstance(blocked_raw, list):
        # Nested objects arrive as pair lists in this model; a JSON
        # object value is a list of pairs, an array is a list too.
        blocked = all(isinstance(item, (list, tuple)) and len(item) == 2 and
                      isinstance(item[0], str) for item in blocked_raw) \
            if blocked_raw else True
        if not blocked:
            raise ValueError(
                "InvalidResponseField:custom_block_screen")
    else:
        raise ValueError("InvalidResponseField:custom_block_screen")
    paa = obj.get("paa_pending")
    paa = paa if isinstance(paa, str) else None
    known = {"sms_wait", "voice_wait", "wa_old_wait", "flash_wait",
             "email_otp_wait", "send_sms_wait", "silent_auth_wait"}
    positive = [v for k, v in waits.items() if k in known and v > 0]
    wait_hint = max(positive) if positive else \
        (retry if retry and retry > 0 else None)
    status_code = {"ok": "Ok", "sent": "Sent", "verified": "Verified",
                   "fail": "Fail"}.get(status, "Unknown" if status
                                        else "<none>")
    hint_text = "<none>" if not has_hints else ",".join([
        opt(code_length), opt(hints["filter"]), opt(hints["prefix"]),
        opt(hints["cc"]), opt(timeout)])
    return ";".join([
        f"status={status_code}", f"wire={opt(status)}",
        f"reason={opt(reason)}", f"login={opt(login)}",
        f"img={opt(len(image) if image is not None else None)}",
        f"aud={opt(len(audio) if audio is not None else None)}",
        "waits=" + ",".join(f"{k}:{waits[k]}" for k in sorted(waits)),
        f"retry={opt(retry)}", f"hints={hint_text}",
        f"blocked={str(blocked).lower()}",
        "unknown=" + ",".join(sorted(obj)),
        f"paa={opt(paa)}",
        "decision=" + reg_decision(
            status, reason, pending, blocked,
            image is not None or audio is not None, login, bool(paa),
            endpoint),
        f"wait_hint={opt(wait_hint)}",
    ])


def registration_fixture():
    cases = [
        ('{"status":"sent","login":"99910000000","future":{"flag":true}}',
         "Code"),
        ('{"status":"sent","login":"99910000000","future":{"flag":true}}',
         "Exist"),
        ('{"status":"ok"}', "Register"),
        ('{"status":"verified"}', "Security"),
        ('{"status":"ok","login":5511999}', "Consent"),
        ('{"status":"ok"}', "Consent"),
        ('{"status":"fail","reason":"incorrect"}', "Exist"),
        ('{"status":"fail"}', "Register"),
        ('{"status":"future","reason":"new_rule"}', "Register"),
        ('{"status":"ok","reason":"something"}', "Register"),
        ('{"status":"fail","image_blob":"aW1hZ2U=","audio_blob":"YXVkaW8",'
         '"sms_wait":"9","future_wait":12}', "Register"),
        ('{"status":"fail","reason":"two_factor_required"}', "Register"),
        ('{"status":"fail","reason":"TOO_MANY"}', "Code"),
        ('{"status":"too_recent"}', "Code"),
        ('{"reason":"no_routes"}', "Code"),
        ('{"status":"ok","pending":"app_store_age","reason":"consent"}',
         "Register"),
        ('{"status":"ok","pending":"dob"}', "Register"),
        ('{"status":"ok","pending":"youth_consent"}', "Register"),
        ('{"status":"ok","reason":"consent"}', "Register"),
        ('{"status":"ok","pending":"other","reason":"consent"}',
         "Register"),
        ('{"status":"ok","pending":"other"}', "Register"),
        ('{"status":"fail","reason":"underage_blocked"}', "Register"),
        ('{"custom_block_screen":{"title":"x"}}', "Register"),
        ('{"custom_block_screen":true,"status":"ok"}', "Register"),
        ('{"custom_block_screen":false,"status":"ok"}', "Register"),
        ('{"custom_block_screen":null,"status":"ok"}', "Register"),
        ('{"reason":"blocked"}', "Consent"),
        ('{"reason":"blocked"}', "Register"),
        ('{"paa_pending":"yes","status":"ok"}', "Consent"),
        ('{"paa_pending":"","status":"ok"}', "Consent"),
        ('{"sms_wait":30,"voice_wait":"45","retry_after":99}', "Code"),
        ('{"sms_wait":-5,"retry_after":"12"}', "Code"),
        ('{"future_wait":70,"retry_after":-1}', "Code"),
        ('{"length":6,"cli_filter":"+55","cli_prefix":"011",'
         '"cli_cc":"55","flash_timeout":30}', "Code"),
        ('{"length":0,"cli_filter":""}', "Code"),
        ('{"length":"4"}', "Code"),
        ('{"flash_timeout":-3}', "Code"),
        ('{"login":0}', "Exist"),
        ('{"login":null,"status":null,"reason":null}', "Register"),
        ('{"image_blob":""}', "Register"),
        ('{"image_blob":"aW1hZ2U"}', "Register"),
        ('{"audio_blob":"-_8="}', "Register"),
        ('{}', "Register"),
        ('{"status":"sent","wa_old_wait":3,"email_otp_wait":8,'
         '"send_sms_wait":5,"silent_auth_wait":2,"flash_wait":6}',
         "Code"),
    ]
    parsed = [{"input": text, "endpoint": endpoint,
               "want": reg_summary(text, endpoint)}
              for text, endpoint in cases]
    errors = [
        ("", "SizeLimit"),
        ("not json", "InvalidJson"),
        ("[1,2]", "InvalidJson"),
        ('{"status":"ok","status":"fail"}', "InvalidJson"),
        ('{"status":42}', "InvalidResponseField:status"),
        ('{"reason":true}', "InvalidResponseField:reason"),
        ('{"pending":[]}', "InvalidResponseField:pending"),
        ('{"login":"12a"}', "InvalidResponseField:login"),
        ('{"login":""}', "InvalidResponseField:login"),
        ('{"login":-5}', "InvalidResponseField:login"),
        ('{"login":1.5}', "InvalidResponseField:login"),
        ('{"login":"123456789012345678901"}',
         "InvalidResponseField:login"),
        ('{"sms_wait":"soon"}', "InvalidResponseField:wait hint"),
        ('{"sms_wait":1.5}', "InvalidResponseField:wait hint"),
        ('{"sms_wait":true}', "InvalidResponseField:wait hint"),
        ('{"retry_after":"-"}', "InvalidResponseField:wait hint"),
        ('{"image_blob":"!!!"}', "InvalidChallenge"),
        ('{"image_blob":42}', "InvalidResponseField:image_blob"),
        ('{"length":33}', "InvalidResponseField:delivery hint"),
        ('{"length":300}', "InvalidResponseField:delivery hint"),
        ('{"cli_filter":"' + "x" * 129 + '"}',
         "InvalidResponseField:delivery hint"),
        ('{"custom_block_screen":"yes"}',
         "InvalidResponseField:custom_block_screen"),
        ('{"custom_block_screen":5}',
         "InvalidResponseField:custom_block_screen"),
    ]
    return {"parse": parsed,
            "errors": [{"input": text, "want": want}
                       for text, want in errors]}


# --- Upload response model ---

def upload_fixture():
    raw_ok = [
        '{"url":"https://x/y","direct_path":"/mms/image/abc"}',
        '{"direct_path":"/d","url":"u","extra":[1,{"a":2}]}',
        '{"url":"","direct_path":""}',
    ]
    raw_err = [
        ('{"url":"u"}', "MissingField:direct_path"),
        ('{"direct_path":"/d"}', "MissingField:url"),
        ('{}', "MissingField:url"),
        ('{"url":42,"direct_path":"/d"}', "InvalidField:url"),
        ('{"url":null,"direct_path":"/d"}', "InvalidField:url"),
        ('{"url":"a","url":"b","direct_path":"/d"}',
         "DuplicateField:url"),
        ('{"url":"a","direct_path":"/d","direct_path":"/e"}',
         "DuplicateField:direct_path"),
        ('[1]', "InvalidJson"),
        ('nope', "InvalidJson"),
    ]
    progress_inputs = [
        (200, '{"resume":"complete","url":"u","direct_path":"/d"}', 100),
        (200, '{"resume":"complete","url":"u"}', 100),
        (200, '{"resume":"complete"}', 100),
        (200, '{"resume":"50"}', 100),
        (200, '{"resume":"0"}', 100),
        (200, '{"resume":"100"}', 100),
        (200, '{"resume":"101"}', 100),
        (200, '{"resume":"+50"}', 100),
        (200, '{"resume":"-50"}', 100),
        (200, '{"resume":" 50"}', 100),
        (200, '{"resume":"50x"}', 100),
        (200, '{"resume":50}', 100),
        (200, '{"resume":null}', 100),
        (200, '{}', 100),
        (200, '{"url":"u","direct_path":"/d"}', 100),
        (404, '{"resume":"complete","url":"u","direct_path":"/d"}', 100),
        (399, '{"resume":"10"}', 100),
        (400, '{"resume":"10"}', 100),
        (200, 'not json', 100),
        (200, '{"resume":"complete","url":42,"direct_path":"/d"}', 100),
        (200, '{"resume":"complete","url":null,"direct_path":"/d"}', 100),
        (200, '{"resume":"10","resume":"20"}', 100),
        (200, '{"resume":"complete","url":"u","direct_path":"/d",'
              '"other":{"x":1}}', 100),
        (200, '{"resume":"18446744073709551615"}', 100),
        (200, '{"resume":"18446744073709551616"}', 100),
    ]

    def progress_want(status, body, total):
        if status >= 400:
            return "NotFound"
        try:
            pairs = json.loads(body, object_pairs_hook=lambda p: p)
            if not isinstance(pairs, list) or not all(
                    isinstance(p, (list, tuple)) and len(p) == 2 and
                    isinstance(p[0], str) for p in pairs):
                return "NotFound"
        except Exception:
            return "NotFound"
        fields = {}
        for key, value in pairs:
            if key in ("url", "direct_path", "resume"):
                if key in fields:
                    return "NotFound"
                if value is not None and not isinstance(value, str):
                    return "NotFound"
                fields[key] = value
        resume = fields.get("resume")
        if resume == "complete":
            if fields.get("url") is not None and \
                    fields.get("direct_path") is not None:
                return f"Complete:{fields['url']}:{fields['direct_path']}"
            return "NotFound"
        if resume is not None and re.fullmatch(r"\+?\d+", resume):
            offset = int(resume)
            if 0 < offset < total and offset < 2**64:
                return f"Resume:{offset}"
        return "NotFound"

    return {
        "raw": [{"input": text,
                 "want": "{url}:{direct_path}".format(
                     **json.loads(text))} for text in raw_ok],
        "raw_errors": [{"input": text, "want": want}
                       for text, want in raw_err],
        "progress": [{"status": status, "input": body, "total": total,
                      "want": progress_want(status, body, total)}
                     for status, body, total in progress_inputs],
    }



# --- Fixture assembly and sealing ---

import sys

sys.path.insert(0, str(HERE))
from seal_10j_history import history_fixture  # noqa: E402
from seal_10j_state import mediaconn_fixture, signal_fixture  # noqa: E402


def fixture():
    return {
        "json": json_fixture(),
        "registration": registration_fixture(),
        "upload": upload_fixture(),
        "history": history_fixture(),
        "mediaconn": mediaconn_fixture(),
        "signal": signal_fixture(),
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10j.constants", None, "response history mediaconn checkout constants")
    for i in range(len(fx["json"]["render"])):
        add("10j.json_render", i, "json value parse and render")
    for i in range(len(fx["json"]["invalid"])):
        add("10j.json_invalid", i, "json invalid input rejected")
    for i in range(len(fx["json"]["numbers"])):
        add("10j.json_number", i, "json number classification")
    add("invariant.10j.json_roundtrip", None, "json render roundtrip")
    for i in range(len(fx["registration"]["parse"])):
        add("10j.reg_parse", i, "registration response json extraction")
    for i in range(len(fx["registration"]["errors"])):
        add("10j.reg_error", i, "registration response json error")
    for i in range(len(fx["upload"]["raw"])):
        add("10j.upload_raw", i, "raw upload response json")
    for i in range(len(fx["upload"]["raw_errors"])):
        add("10j.upload_raw_error", i, "raw upload response json error")
    for i in range(len(fx["upload"]["progress"])):
        add("10j.upload_progress", i, "upload progress json parsing")
    for i in range(len(fx["history"]["conversations"])):
        add("10j.history_conversation", i, "typed conversation decode")
    for i in range(len(fx["history"]["calls"])):
        add("10j.history_call", i, "typed call log decode")
    for i in range(len(fx["history"]["typed"])):
        add("10j.history_typed", i, "typed history sync decode")
    for i in range(len(fx["history"]["errors"])):
        add("10j.history_error", i, "typed history decode error")
    for i in range(len(fx["history"]["stream"])):
        add("10j.history_stream", i, "history stream drain and remainder")
    for i in range(len(fx["history"]["names"])):
        add("10j.history_sync_name", i, "history sync type name")
    for i in range(len(fx["mediaconn"]["expiry"])):
        add("10j.mediaconn_expiry", i, "mediaconn expiry")
    for i in range(len(fx["mediaconn"]["scenarios"])):
        add("10j.mediaconn_scenario", i, "mediaconn refresh scenario")
    for i in range(len(fx["mediaconn"]["failures"])):
        add("10j.mediaconn_failure", i, "mediaconn failure class")
    add("10j.mediaconn_effect", None, "mediaconn source effect run")
    for i in range(len(fx["signal"]["scenarios"])):
        add("10j.signal_scenario", i, "signal checkout scenario")
    for i in range(len(fx["signal"]["eviction"])):
        add("10j.signal_eviction", i, "signal eviction candidates")
    for i in range(len(fx["signal"]["eviction"])):
        add("10j.signal_byte_evict", i, "byte cache eviction model")
    for i in range(len(fx["signal"]["cold"])):
        add("10j.signal_cold", i, "cold checkout decision")
    for i in range(len(fx["signal"]["compact"])):
        add("10j.signal_compact", i, "user index compaction admission")
    add("10j.signal_effect", None, "session checkout backend effect")
    add("invariant.10j.checkout_restore", None,
        "checkout restore roundtrip invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" /
               "response_history_mediaconn_checkout.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10j.", "invariant.10j."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a+10b+10c+10d")
    if "10j" not in slice_name:
        slice_name = slice_name + "+10j"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks", "",
             f"{len(checks)} checks. Oracle pin `{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        entries.append({"path": rel.as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(
                            path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel10", "slice": slice_name,
                "blood": "0.0.22", "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(sha_lines,
                         key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: {len(checks)} checks "
          f"({len(new)} in 10j), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
