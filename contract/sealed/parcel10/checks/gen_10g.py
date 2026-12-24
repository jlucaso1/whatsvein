#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10g checks.

Imported by run_checks.py; kinds are prefixed `10g.`. Fixture data is
fixtures/media_flush_engines.json. fx_fill32/fx_to_hex/fx_opt_str and
fx_vec_hex come from the run_checks prelude in the same harness.
"""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\n", "\\n").replace("\t", "\\t")
             .replace("\r", "\\r"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def bytes_lit(hexs) -> str:
    data = bytes.fromhex(hexs) if hexs else b""
    return "[" + ", ".join(str(x) for x in data) + "]"


def opt_bytes(hexs) -> str:
    return "Option.None" if hexs is None else f"Option.Some({bytes_lit(hexs)})"


def opt_str(v) -> str:
    return "Option.None" if v is None else f"Option.Some({q(v)})"


def opt_u64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def outcome(expr: str, err_type: str) -> str:
    return (f'try {{ let _v = {expr}?; "ok" }} '
            f'catch {{ e => {P}.{err_type}.code(e) }}')


def meta_lit(m) -> str:
    return (f"{P}.DownloadableMeta {{ direct_path: {opt_str(m['direct_path'])}, "
            f"static_url: {opt_str(m['static_url'])}, "
            f"media_key: {opt_bytes(m['media_key'])}, "
            f"file_enc_sha256: {opt_bytes(m['enc_hash'])}, "
            f"file_sha256: {opt_bytes(m['plain_hash'])}, "
            f"file_length: {opt_u64(m['file_length'])}, "
            f"media_type: {P}.MediaType.{m['type']}, "
            f"requires_encrypted_hash: {b(m['requires_encrypted_hash'])} }}")


def record_lit(r) -> str:
    return (f"{P}.FlushRecordState {{ address: {q(r['address'])}, "
            f"entry: {P}.FlushEntryKind.{r['entry']}, "
            f"version: {r['version']}, dirty: {b(r['dirty'])}, "
            f"deleted: {b(r['deleted'])}, gate_pending: {b(r['gate'])}, "
            f"reservation_pending: {b(r['reservation'])}, "
            f"wire_snapshot: {b(r['wire'])} }}")


def records_lit(records) -> str:
    return "[" + ", ".join(record_lit(r) for r in records) + "]"


def gen_10g(fx, check) -> list[str]:
    kind, case = check["kind"], check["case"]
    if kind == "10g.constants":
        c = fx["constants"]
        pairs = [
            ("MEDIA_AES_BLOCK_SIZE", "aes_block"),
            ("MEDIA_SHA256_BLOCK_SIZE", "sha_block"),
            ("MEDIA_STREAM_CHUNK_SIZE", "chunk"),
            ("MEDIA_WITHHELD", "withheld"),
            ("MEDIA_KEY_EXPANDED_LEN", "expanded"),
            ("MEDIA_SIDECAR_CHUNK", "sidecar_chunk"),
            ("MEDIA_SIDECAR_MAC_LEN", "sidecar_mac"),
            ("MEDIA_SIDECAR_OVERLAP", "sidecar_overlap"),
            ("MEDIA_ENCRYPT_BATCH", "encrypt_batch"),
            ("MEDIA_WRITE_FLUSH", "write_flush"),
            ("SESSION_CHECK_BATCH_SIZE", "session_batch"),
            ("MANUAL_RECONNECT_ATTEMPT", "manual_attempt"),
            ("WORKER_GENERATION_MAX", "generation_max"),
            ("STABLE_CONNECTION_RESET_MS", "stable_ms"),
            ("MAX_BACKOFF_ATTEMPTS", "max_backoff_attempts"),
            ("SIGNAL_FLUSH_WINDOW_MS", "flush_window_ms"),
            ("SIGNAL_FLUSH_RETRY_CEILING_MS", "flush_ceiling_ms"),
            ("FLUSH_RUNNING", "flush_running"),
            ("FLUSH_DIRTY", "flush_dirty"),
            ("MEDIA_AUTH_REFRESH_RETRY_ATTEMPTS", "auth_refresh_attempts"),
            ("RESUMABLE_UPLOAD_THRESHOLD", "resumable_threshold"),
            ("SYNC_RETRY_BACKOFF_MIN_MS", "sync_backoff_min_ms"),
            ("SYNC_RETRY_BACKOFF_MAX_MS", "sync_backoff_max_ms"),
            ("SYNC_RETRY_MAX_ATTEMPTS", "sync_max_attempts"),
            ("SYNC_RETRY_MAX_ROUNDS", "sync_max_rounds"),
            ("MAX_SYNC_PAGES", "max_sync_pages"),
        ]
        lines = [f"assert {P}.{name} == {c[key]}" for name, key in pairs]
        lines.append(
            f"assert {P}.WHATSAPP_WEB_ORIGIN == {q(c['web_origin'])}")
        return lines
    if kind == "10g.media_keys":
        c = fx["media_keys"][case]
        return [
            f"let expanded = {P}.media_expanded_keys({bytes_lit(c['key'])}, "
            f"{P}.MediaType.{c['type']})",
            f"assert fx_vec_hex(expanded) == {q(c['expanded'])}",
            f"let keys = {P}.media_keys({bytes_lit(c['key'])}, "
            f"{P}.MediaType.{c['type']})",
            f"assert fx_to_hex(keys.iv) == {q(c['iv'])}",
            f"assert fx_to_hex(keys.cipher_key) == {q(c['cipher'])}",
            f"assert fx_to_hex(keys.mac_key) == {q(c['mac'])}",
        ]
    if kind == "10g.aes_block":
        c = fx["aes_block"][case]
        key = bytes_lit(c["key"])
        block = bytes_lit(c["block"])
        return [
            f"let cipher = {P}.media_aes256_encrypt_block({key}, {block})",
            f"assert fx_to_hex(cipher) == {q(c['cipher'])}",
            f"assert fx_to_hex({P}.media_aes256_decrypt_block({key}, cipher))"
            f" == {q(c['block'])}",
        ]
    if kind == "10g.encrypt":
        c = fx["encrypt"][case]
        override = ("Option.None" if c["override"] is None
                    else f"Option.Some({b(c['override'])})")
        lines = [
            f"let enc = {P}.encrypt_media_with_key_and_sidecar("
            f"{bytes_lit(c['pt'])}, {P}.MediaType.{c['type']}, "
            f"fx_fill32({c['key_byte']}), {override})?",
            f"assert fx_vec_hex(enc.data_to_upload) == {q(c['data'])}",
            f"assert fx_to_hex(enc.media_key) == "
            f"fx_to_hex(fx_fill32({c['key_byte']}))",
            f"assert fx_to_hex(enc.file_sha256) == {q(c['sha'])}",
            f"assert fx_to_hex(enc.file_enc_sha256) == {q(c['enc_sha'])}",
            f"assert fx_opt_vec_hex(enc.streaming_sidecar) == "
            f"{q(c['sidecar'] or '<none>')}",
            f"assert enc.data_to_upload.len() == "
            f"{P}.encrypted_len({len(bytes.fromhex(c['pt']))})",
        ]
        return lines
    if kind == "10g.encrypt_stream":
        c = fx["encrypt_stream"]
        lines = [
            f"let state = {P}.media_encryptor_new(fx_fill32({c['key_byte']}), "
            f"{P}.MediaType.{c['type']}, true)?",
            "let out: Vec<u8> = []",
            f"let pt: Vec<u8> = {bytes_lit(c['pt'])}",
            "let pos: u64 = 0",
        ]
        for chunk, emitted in zip(c["chunks"], c["emitted"]):
            lines += [
                f"let part = {P}.media_encryptor_update(mut state, "
                f"pt.slice(pos, pos + {chunk}))",
                f"assert part.len() == {emitted}",
                "for byte in part { out.push(byte) }",
                f"pos += {chunk}",
            ]
        lines += [
            f"assert {P}.media_encryptor_file_length(state) == "
            f"{len(bytes.fromhex(c['pt']))}",
            "let done = ${P}.media_encryptor_finalize(state)?".replace(
                "${P}", P),
            "for byte in done.0 { out.push(byte) }",
            f"assert fx_vec_hex(out) == {q(c['data'])}",
            f"assert fx_to_hex(done.1.file_sha256) == {q(c['sha'])}",
            f"assert fx_to_hex(done.1.file_enc_sha256) == {q(c['enc_sha'])}",
            f"assert done.1.file_length == {len(bytes.fromhex(c['pt']))}",
            f"assert fx_opt_vec_hex(done.1.streaming_sidecar) == "
            f"{q(c['sidecar'])}",
        ]
        return lines
    if kind == "10g.encrypt_live":
        return [
            "provide { std.sys.Random.Fixed } {",
            f"    let enc = {P}.encrypt_media_live([1, 2, 3], "
            f"{P}.MediaType.Image, Option.None)?",
            "    assert enc.data_to_upload.len() == 26",
            f"    let pt = {P}.verify_and_decrypt(enc.data_to_upload, "
            "enc.media_key, " + f"{P}.MediaType.Image)?",
            "    assert pt == [1, 2, 3]",
            "}",
        ]
    if kind == "10g.decrypt_ok":
        c = fx["decrypt_ok"][case]
        return [
            f"let pt = {P}.verify_and_decrypt_with_hashes("
            f"{bytes_lit(c['payload'])}, fx_fill32({c['key_byte']}), "
            f"{P}.MediaType.{c['type']}, {opt_bytes(c['enc_hash'])}, "
            f"{opt_bytes(c['plain_hash'])})?",
            f"assert fx_vec_hex(pt) == {q(c['pt'])}",
        ]
    if kind == "10g.decrypt_err":
        c = fx["decrypt_err"][case]
        expr = (f"{P}.verify_and_decrypt_with_hashes("
                f"{bytes_lit(c['payload'])}, fx_fill32({c['key_byte']}), "
                f"{P}.MediaType.{c['type']}, {opt_bytes(c['enc_hash'])}, "
                f"{opt_bytes(c['plain_hash'])})")
        return [
            f"let outcome = try {{ let _v = {expr}?; \"ok\" }} catch "
            f"{{ e => \"${{{P}.MediaDecryptionError.code(e)}}:"
            f"${{{P}.media_decryption_error_detail(e)}}\" }}",
            f"assert outcome == {q(c['code'] + ':' + c['detail'])}",
        ]
    if kind == "10g.plaintext_hash":
        c = fx["plaintext_hash"][case]
        if c["ok"]:
            return [f"assert {P}.validate_plaintext_sha256("
                    f"{bytes_lit(c['data'])}, {bytes_lit(c['expected'])})?"]
        return [
            f"let outcome = try {{ let _v = {P}.validate_plaintext_sha256("
            f"{bytes_lit(c['data'])}, {bytes_lit(c['expected'])})?; \"ok\" }} "
            f"catch {{ e => {P}.MediaDecryptionError.message(e) }}",
            f"assert outcome == {q('SHA-256 mismatch for plaintext media: expected ' + c['expected'] + ', got ' + c['got'])}",
        ]
    if kind == "10g.decrypt_stream":
        c = fx["decrypt_stream"]
        lines = [
            f"let state = {P}.media_decryptor_new(fx_fill32({c['key_byte']}), "
            f"{P}.MediaType.{c['type']}, true, true)",
            "let out: Vec<u8> = []",
            f"let payload: Vec<u8> = {bytes_lit(c['payload'])}",
            "let pos: u64 = 0",
        ]
        for chunk, emitted in zip(c["chunks"], c["emitted_total"]):
            lines += [
                f"let part = {P}.media_decryptor_push(mut state, "
                f"payload.slice(pos, pos + {chunk}))",
                "for byte in part { out.push(byte) }",
                f"assert out.len() == {emitted}",
                f"assert {P}.media_decryptor_bytes_written(state) == {emitted}",
                f"pos += {chunk}",
            ]
        lines += [
            f"let done = {P}.media_decryptor_finish(state, "
            f"{opt_bytes(c['enc_sha'])}, {opt_bytes(c['sha'])})?",
            "for byte in done.0 { out.push(byte) }",
            f"assert fx_vec_hex(out) == {q(c['pt'])}",
            f"assert done.1 == {len(bytes.fromhex(c['pt']))}",
        ]
        return lines
    if kind == "10g.decrypt_stream_err":
        c = fx["decrypt_stream_err"][case]
        return [
            f"let state = {P}.media_decryptor_new(fx_fill32({c['key_byte']}), "
            f"{P}.MediaType.{c['type']}, true, true)",
            f"let _pushed = {P}.media_decryptor_push(mut state, "
            f"{bytes_lit(c['payload'])})",
            f"let outcome = try {{ let _v = {P}.media_decryptor_finish("
            f"state, {opt_bytes(c['enc_hash'])}, "
            f"{opt_bytes(c['plain_hash'])})?; \"ok\" }} catch "
            f"{{ e => {P}.MediaDecryptionError.code(e) }}",
            f"assert outcome == {q(c['code'])}",
        ]
    if kind == "10g.sidecar":
        c = fx["sidecar"][case]
        return [
            "let blob: Vec<u8> = []",
            f"for i in 0..{c['length']} {{ blob.push((i % 251).to_u8()) }}",
            f"let mac_key: [u8; 32] = fx_fill32({c['key_byte']})",
            "let iv: [u8; 16] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, "
            "13, 14, 15]",
            f"assert fx_vec_hex({P}.media_sidecar(mac_key, iv, blob)) == "
            f"{q(c['sidecar'])}",
        ]
    if kind == "invariant.10g.encrypt_decrypt_roundtrip":
        lines = []
        for length in (0, 1, 15, 16, 31, 64, 255):
            lines += [
                "let pt: Vec<u8> = []",
                f"for i in 0..{length} {{ pt.push((i % 251).to_u8()) }}",
                f"let enc = {P}.encrypt_media_with_key(pt, "
                f"{P}.MediaType.Video, fx_fill32(17))?",
                f"assert enc.data_to_upload.len() == {P}.encrypted_len({length})",
                f"assert {P}.verify_and_decrypt(enc.data_to_upload, "
                f"fx_fill32(17), {P}.MediaType.Video)? == pt",
            ]
        return lines
    if kind == "10g.http_models":
        return [
            f"let req = {P}.http_request_get(\"https://cdn.example/x\")",
            "assert req.method == \"GET\"",
            "assert req.body.is_none()",
            f"let req = {P}.http_request_with_header(req, \"Origin\", "
            "\"https://web.whatsapp.com\")",
            f"let req = {P}.http_request_with_header(req, \"X-Test\", \"1\")",
            f"let req = {P}.http_request_with_header(req, \"Origin\", "
            "\"https://adapted.invalid\")",
            "assert req.headers.len() == 2",
            f"assert fx_opt_str({P}.http_request_header(req, \"Origin\")) == "
            "\"https://adapted.invalid\"",
            f"assert {P}.http_request_header(req, \"origin\").is_none()",
            f"let req = {P}.http_request_with_body("
            f"{P}.http_request_post(\"https://cdn.example/up\"), [9, 8])",
            "assert req.method == \"POST\"",
            "assert req.body == Option.Some([9, 8])",
            f"let resp = {P}.http_response_new(503, [114, 101, 116, 114, 121])",
            "assert resp.status_code == 503",
            f"assert {P}.http_response_body_string(resp)? == \"retry\"",
            f"let bad = {P}.http_response_new(200, [255])",
            f"assert {outcome(P + '.http_response_body_string(bad)', 'HttpError')} "
            "== \"Adapter\"",
            f"assert {P}.HttpError.code({P}.HttpError.StreamingUnsupported) "
            "== \"StreamingUnsupported\"",
            f"assert {P}.HttpError.message({P}.HttpError.StreamingUnsupported) "
            "== \"Streaming not supported by this HTTP client\"",
            f"assert {P}.HttpError.message("
            f"{P}.HttpError.UploadStreamingUnsupported) == "
            "\"Upload streaming not supported by this HTTP client\"",
            f"assert {P}.HttpError.message({P}.HttpError.Timeout(\"slow\")) "
            "== \"HTTP request timed out: slow\"",
            f"assert {P}.HttpError.message({P}.HttpError.Adapter(\"boom\")) "
            "== \"boom\"",
            f"assert {P}.http_error_is_timeout({P}.HttpError.Timeout(\"x\"))",
            f"assert {P}.http_error_is_timeout({P}.HttpError.Adapter(\"x\")) "
            "== false",
            f"assert {P}.HttpError.code({P}.http_error_from_io_kind("
            "\"TimedOut\", \"deadline\")) == \"Timeout\"",
            f"assert {P}.HttpError.code({P}.http_error_from_io_kind("
            "\"ConnectionRefused\", \"no\")) == \"Adapter\"",
            f"assert {P}.http_status_error_message(404) == "
            "\"HTTP status 404\"",
        ]
    if kind == "10g.http_client_effect":
        return [
            f"let cell = {P}.http_memory_client(["
            f"{P}.http_response_new(200, [111, 107]), "
            f"{P}.http_response_new(404, [])])",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.HttpClient.Memory(cell.share()) }} {{",
            f"    assert {P}.http_supports_streaming() == false",
            f"    assert {P}.http_supports_async_streaming() == false",
            f"    assert {P}.http_supports_upload_streaming() == false",
            f"    let first = {P}.http_execute("
            f"{P}.http_request_get(\"https://cdn.example/a\"))?",
            "    assert first.status_code == 200",
            f"    let second = {P}.http_execute("
            f"{P}.http_request_get(\"https://cdn.example/b\"))?",
            "    assert second.status_code == 404",
            f"    assert {outcome(P + '.http_execute(' + P + '.http_request_get(\"https://cdn.example/c\"))', 'HttpError')} == \"Adapter\"",
            f"    assert {outcome(P + '.http_execute_upload(' + P + '.http_request_post(\"https://cdn.example/up\"), [1], 1)', 'HttpError')} == \"UploadStreamingUnsupported\"",
            "}",
            f"assert {P}.str_list_join({P}.http_memory_calls(cell), \",\") == "
            "\"GET https://cdn.example/a,GET https://cdn.example/b,"
            "GET https://cdn.example/c,POST https://cdn.example/up\"",
        ]
    if kind == "10g.metadata":
        c = fx["http"]["metadata"][case]
        expr = f"{P}.validate_download_metadata({meta_lit(c['meta'])})"
        return [f"assert {outcome(expr, 'DownloadPreparationError')} == "
                f"{q(c['want'])}"]
    if kind == "10g.prepare":
        c = fx["http"]["prepare"][case]
        hosts = "[" + ", ".join(
            f"{P}.media_host_new({q(h)})" for h in c["hosts"]) + "]"
        expr = (f"{P}.prepare_download_requests_with_hosts("
                f"{meta_lit(c['meta'])}, {hosts})")
        if "error" in c:
            return [f"assert {outcome(expr, 'DownloadPreparationError')} == "
                    f"{q(c['error'])}"]
        lines = [f"let requests = {expr}?",
                 f"assert requests.len() == {len(c['want'])}"]
        for i, url in enumerate(c["want"]):
            lines.append(f"assert requests[{i}].url == {q(url)}")
            lines.append(
                f"assert {P}.media_decryption_is_encrypted("
                f"requests[{i}].decryption) == {b(c['encrypted'])}")
        if c["want"]:
            host = c["want"][0].split("/")[2]
            lines.append(
                f"assert {P}.download_request_debug(requests[0]).contains("
                f"{q(host)})")
            lines.append(
                f"assert {P}.download_request_debug(requests[0]).contains("
                "\"token=\") == false")
        return lines
    if kind == "10g.same_host":
        c = fx["http"]["same_host"][case]
        return [f"assert {P}.same_media_host({q(c['a'])}, {q(c['b'])}) == "
                f"{b(c['want'])}"]
    if kind == "10g.profile":
        c = fx["http"]["profile"][case]
        routes = "[" + ", ".join(
            f"{P}.MediaUploadRoute {{ media_type: {P}.MediaType.{t}, "
            f"path: {q(p)} }}" for t, p in c["routes"]) + "]"
        expr = (f"{P}.mobile_media_http_profile_new({q(c['ua'])}, "
                f"{opt_str(c['origin'])}, {routes})")
        lines = [f"assert {outcome(expr, 'MobileMediaHttpProfileError')} == "
                 f"{q(c['want'])}"]
        if c["want"] == "ok" and c["routes"]:
            lines.append(
                f"assert {P}.mobile_media_http_profile_upload_path("
                f"{expr}?, {P}.MediaType.{c['routes'][0][0]}) == "
                f"{q(c['routes'][0][1])}")
        return lines
    if kind == "10g.profile_native_apply":
        return [
            f"let profile = {P}.mobile_media_http_profile_native_mms("
            "\"WhatsApp/synthetic A\")?",
            f"assert {P}.mobile_media_http_profile_upload_path(profile, "
            f"{P}.MediaType.Ptt) == \"/mms/ptt\"",
            f"assert {P}.mobile_media_http_profile_upload_path(profile, "
            f"{P}.MediaType.Gif) == \"/mms/gif\"",
            f"assert {P}.mobile_media_http_profile_upload_path(profile, "
            f"{P}.MediaType.Sticker) == \"/mms/sticker\"",
            f"assert {P}.mobile_media_http_profile_upload_path(profile, "
            f"{P}.MediaType.Image) == \"/mms/image\"",
            f"let req = {P}.http_request_with_header("
            f"{P}.http_request_with_header("
            f"{P}.http_request_get(\"https://cdn.example/x\"), \"origin\", "
            "\"https://web.whatsapp.com\"), \"user-agent\", \"old\")",
            f"let applied = {P}.mobile_media_http_profile_apply(profile, req)",
            "assert applied.headers.len() == 1",
            f"assert fx_opt_str({P}.http_request_header(applied, "
            "\"User-Agent\")) == \"WhatsApp/synthetic A\"",
            f"let with_origin = {P}.mobile_media_http_profile_new(\"test\", "
            "Option.Some(\"https://adapted.invalid\"), [])?",
            f"let applied2 = {P}.mobile_media_http_profile_apply("
            "with_origin, req)",
            "assert applied2.headers.len() == 2",
            f"assert fx_opt_str({P}.http_request_header(applied2, "
            "\"Origin\")) == \"https://adapted.invalid\"",
        ]
    if kind == "10g.upload_requests":
        tok = "abc-DEF_123"
        return [
            f"let req = {P}.build_upload_request(\"mmg.whatsapp.net\", "
            f"\"/mms/image\", \"auth42\", {q(tok)}, Option.None)",
            "assert req.method == \"POST\"",
            f"assert req.url == \"https://mmg.whatsapp.net/mms/image/{tok}"
            f"?auth=auth42&token={tok}\"",
            f"assert fx_opt_str({P}.http_request_header(req, "
            "\"Content-Type\")) == \"application/octet-stream\"",
            f"assert fx_opt_str({P}.http_request_header(req, \"Origin\")) == "
            "\"https://web.whatsapp.com\"",
            f"let resumed = {P}.build_upload_request(\"mmg.whatsapp.net\", "
            f"\"/mms/image\", \"auth42\", {q(tok)}, Option.Some(500))",
            f"assert resumed.url == \"https://mmg.whatsapp.net/mms/image/"
            f"{tok}?auth=auth42&token={tok}&file_offset=500\"",
            f"let check = {P}.build_resume_check_request("
            f"\"mmg.whatsapp.net\", \"/mms/image\", \"auth42\", {q(tok)})",
            f"assert check.url == \"https://mmg.whatsapp.net/mms/image/"
            f"{tok}?auth=auth42&token={tok}&resume=1\"",
            "assert check.headers.len() == 1",
            f"assert {P}.upload_token(fx_fill32(2)) == "
            f"{q('AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI')}",
        ]
    if kind == "10g.progress":
        c = fx["http"]["progress"][case]
        body = bytes_lit(c["body"].encode().hex())
        return [
            f"let result = {P}.parse_upload_progress({c['status']}, {body}, "
            f"{c['total']})",
            f"assert {P}.UploadExistsResult.code(result) == {q(c['code'])}",
            f"assert {P}.upload_exists_url(result) == {q(c['url'])}",
            f"assert {P}.upload_exists_direct_path(result) == {q(c['path'])}",
            f"assert {P}.upload_exists_offset(result) == {c['offset']}",
        ]
    if kind == "10g.resume_plan":
        c = fx["http"]["resume_plan"][case]
        if c["result"] == "Complete":
            result = f"{P}.UploadExistsResult.Complete(\"https://h/u\", \"/d\")"
        elif c["result"] == "Resume":
            result = f"{P}.UploadExistsResult.Resume({c['offset']})"
        else:
            result = f"{P}.UploadExistsResult.NotFound"
        return [
            f"let plan = {P}.upload_resume_plan({c['len']}, {result})",
            f"assert {P}.UploadResumePlan.code(plan) == {q(c['want'])}",
        ]
    if kind == "10g.status":
        c = fx["http"]["status"][case]
        return [
            f"assert {P}.is_media_auth_error({c['status']}) == {b(c['auth'])}",
            f"assert {P}.is_media_throttle_status({c['status']}) == "
            f"{b(c['throttle'])}",
            f"assert {P}.DownloadStatusClass.code("
            f"{P}.download_status_class({c['status']})) == {q(c['class'])}",
            f"assert {P}.download_status_message({c['status']}) == "
            f"{q(c['message'])}",
            f"assert {P}.download_should_refresh_route({c['status']}) == "
            f"{b(c['refresh'])}",
        ]
    if kind == "10g.download_decision":
        c = fx["http"]["download_decision"][case]
        if c["kind"] == "Status":
            failure = f"{P}.DownloadFailureKind.Status({c['status']})"
        else:
            failure = f"{P}.DownloadFailureKind.{c['kind']}"
        return [
            f"assert {P}.DownloadRetryDecision.code("
            f"{P}.download_retry_decision({failure}, {c['attempt']}, "
            f"{c['max']})) == {q(c['want'])}"]
    if kind == "10g.upload_decision":
        c = fx["http"]["upload_decision"][case]
        return [
            f"assert {P}.UploadRetryDecision.code("
            f"{P}.upload_retry_decision({c['status']}, {c['attempt']})) == "
            f"{q(c['want'])}"]
    if kind == "10g.upload_source":
        return [
            f"let source = {P}.upload_source_new([10, 11, 12, 13])",
            f"assert {P}.upload_source_len(source) == 4",
            f"assert {P}.upload_source_is_empty(source) == false",
            f"assert {P}.upload_source_reader_from(source, 0) == "
            "[10, 11, 12, 13]",
            f"assert {P}.upload_source_reader_from(source, 2) == [12, 13]",
            f"assert {P}.upload_source_reader_from(source, 99) == []",
            f"assert {P}.upload_source_is_empty({P}.upload_source_new([]))",
        ]
    if kind == "10g.flush_order":
        return [
            f"assert {P}.str_list_join({P}.flush_phase_order(), \",\") == "
            "\"Sessions,Identities,SenderKeys\"",
            f"assert {P}.FlushPhase.code({P}.FlushPhase.Sessions) == "
            "\"Sessions\"",
        ]
    if kind == "10g.flush_collect":
        c = fx["flush"]["collect"][case]
        return [
            f"let batch = {P}.flush_collect({P}.FlushPhase.{c['phase']}, "
            f"{records_lit(c['records'])})",
            f"assert {P}.flush_batch_summary(batch) == "
            f"{q(c['writes'] + '|' + c['deletes'])}",
        ]
    if kind == "10g.flush_apply":
        c = fx["flush"]["apply"][case]
        batch = ("[" + ", ".join(
            f"{P}.FlushWrite {{ address: {q(a)}, version: {v} }}"
            for a, v in c["batch"]) + "]")
        deletes = "[" + ", ".join(q(d) for d in c["deletes"]) + "]"
        if c["op"] == "writes":
            expr = (f"{P}.flush_apply_writes({P}.FlushPhase.{c['phase']}, "
                    f"{records_lit(c['records'])}, {batch}, "
                    f"{b(c['success'])})")
            return [f"assert {P}.flush_records_summary({expr}) == "
                    f"{q(c['want'])}"]
        expr = (f"{P}.flush_apply_deletes({P}.FlushPhase.{c['phase']}, "
                f"{records_lit(c['records'])}, {deletes}, "
                f"{b(c['success'])})")
        return [
            f"let applied = {expr}",
            f"assert {P}.flush_records_summary(applied.0) == {q(c['want'])}",
            f"assert {P}.str_list_join(applied.1, \",\") == {q(c['acked'])}",
        ]
    if kind == "10g.prekey_probe":
        c = fx["flush"]["probe"][case]
        return [
            f"assert {P}.PrekeyProbe.code({P}.prekey_probe("
            f"{b(c['intent'])}, {b(c['dirty'])}, {b(c['deleted'])}, "
            f"{P}.FlushEntryKind.{c['entry']})) == {q(c['want'])}"]
    if kind == "10g.prekey_probe_backend":
        c = fx["flush"]["probe_backend"][case]
        return [
            f"assert {P}.PrekeyProbe.code({P}.prekey_probe_backend("
            f"{P}.PrekeyProbe.{c['probe']}, {b(c['row'])}, "
            f"{b(c['decodes'])}, {b(c['absent'])})) == {q(c['want'])}"]
    if kind == "10g.prekey_retire":
        c = fx["flush"]["retire"][case]
        return [
            f"assert {P}.prekey_retire_decision({P}.PrekeyProbe.{c['live']}, "
            f"{P}.PrekeyProbe.{c['snapshot']}) == {b(c['want'])}"]
    if kind == "10g.flush_engine":
        return gen_flush_engine(fx["flush"]["engine"][case])
    if kind == "10g.flush_scheduler":
        c = fx["flush"]["scheduler"][case]
        return [
            f"let decided = {P}.flush_schedule({c['word']}, {c['lane']}, "
            f"{c['live']})",
            f"assert {P}.FlushScheduleDecision.code(decided.1) == "
            f"{q(c['want'])}",
            f"assert decided.0 == {c['next']}",
            f"assert {P}.pack_flush_state({c['next'] >> 2}, "
            f"{c['next'] & 3}) == {c['next']}",
        ]
    if kind == "10g.flush_settle":
        c = fx["flush"]["settle"][case]
        return [
            f"let decided = {P}.flush_settle({c['word']}, {c['generation']})",
            f"assert {P}.FlushSettleDecision.code(decided.1) == {q(c['want'])}",
            f"assert decided.0 == {c['next']}",
        ]
    if kind == "10g.flush_backoff":
        c = fx["flush"]["backoff"][case]
        return [f"assert {P}.flush_retry_backoff_ms({c['current']}) == "
                f"{c['want']}"]
    if kind == "10g.flush_gate":
        c = fx["flush"]["gate"][case]
        want_try = {"true": "Option.Some(true)",
                    "false": "Option.Some(false)",
                    "none": "Option.None"}[c["try"]]
        return [
            f"assert {P}.try_needs_pre_wire_flush({b(c['session'])}, "
            f"{b(c['sender'])}, {b(c['pending'])}) == {want_try}",
            f"assert {P}.pre_wire_flush_required({b(c['session'])}, "
            f"{b(c['sender'])}) == {b(c['required'])}",
            f"assert {P}.SignalCommitOutcome.code("
            f"{P}.signal_commit_outcome_for_gate({b(c['required'])})) == "
            f"{q('CommittedWrite' if c['required'] else 'DurableLease')}",
        ]
    if kind == "10g.fib":
        c = fx["session"]["fib"][case]
        return [f"assert {P}.fibonacci_base_millis({c['attempt']}) == "
                f"{c['want']}"]
    if kind == "10g.backoff_delay":
        c = fx["session"]["delay"][case]
        return [
            f"assert {P}.backoff_sample_max({c['base']}) == {c['sample_max']}",
            f"assert {P}.backoff_delay_ms({c['base']}, {c['sample']}) == "
            f"{opt_u64(c['want'])}",
        ]
    if kind == "10g.backoff_reset":
        c = fx["session"]["reset"][case]
        return [
            f"assert {P}.should_reset_backoff({opt_u64(c['connected_at'])}, "
            f"{c['now']}, {b(c['penalty'])}) == {b(c['want'])}"]
    if kind == "10g.next_attempt":
        c = fx["session"]["next_attempt"][case]
        return [f"assert {P}.next_backoff_attempt({c['previous']}) == "
                f"{c['want']}"]
    if kind == "10g.reconnect_action":
        c = fx["session"]["action"][case]
        return [
            f"assert {P}.ReconnectAction.code({P}.reconnect_action("
            f"{b(c['stopping'])}, {b(c['expected'])})) == {q(c['want'])}"]
    if kind == "10g.generation":
        c = fx["session"]["generation"][case]
        expr = f"{P}.worker_generation_new({c['value']})"
        want = "ok" if c["ok"] else "GenerationExhausted"
        lines = [f"assert {outcome(expr, 'LifecycleError')} == {q(want)}"]
        if c["ok"] and c["value"] < (1 << 62) - 1:
            lines.append(
                f"assert {P}.worker_generation_next({c['value']})? == "
                f"{c['value'] + 1}")
        if c["value"] == (1 << 62) - 1:
            lines.append(
                f"assert {outcome(P + '.worker_generation_next(' + str(c['value']) + ')', 'LifecycleError')} == \"GenerationExhausted\"")
        return lines
    if kind == "10g.lifecycle_error":
        c = fx["session"]["errors"][case]
        return [
            f"assert {P}.LifecycleError.code({P}.LifecycleError.{c['code']})"
            f" == {q(c['code'])}",
            f"assert {P}.LifecycleError.message("
            f"{P}.LifecycleError.{c['code']}) == {q(c['message'])}",
        ]
    if kind == "10g.lifecycle":
        return gen_lifecycle(fx["session"]["lifecycle"][case])
    if kind == "10g.exchange":
        return [
            f"let registered = {P}.registered_exchange_new(7)",
            f"let sending = {P}.registered_exchange_begin_send(registered)",
            f"let awaiting = {P}.sending_exchange_sent(sending)",
            f"let completed = {P}.awaiting_exchange_response(awaiting, 42)",
            f"assert {P}.completed_exchange_registration(completed) == 7",
            f"assert {P}.completed_exchange_into_response(completed) == 42",
        ]
    if kind == "10g.publication":
        return [
            f"let prepared = {P}.prepared_signal_new([7, 7, 7])",
            f"let committing = {P}.prepared_signal_begin_commit(prepared)",
            f"let durable = {P}.committing_signal_confirm(committing, "
            f"{P}.SignalCommitOutcome.CommittedWrite)",
            f"assert {P}.durable_signal_payload(durable) == [7, 7, 7]",
            f"assert {P}.durable_signal_into_payload(durable) == [7, 7, 7]",
            f"assert {P}.SignalCommitOutcome.code("
            f"{P}.SignalCommitOutcome.DurableLease) == \"DurableLease\"",
        ]
    if kind == "10g.retry_route":
        c = fx["session"]["retry_route"][case]
        route = f"{P}.RetransmissionRoute.{c['route']}"
        return [
            f"assert {P}.RetransmissionRoute.code({route}) == {q(c['route'])}",
            f"assert {P}.retransmission_route_uses_sender_key({route}) == "
            f"{b(c['sender_key'])}",
            f"let admission = {P}.retransmission_route_device_checked("
            f"{route}, true, false)",
            "assert admission.is_some()",
            f"let admission = admission ?? {P}.retry_admission_new({route})",
            f"assert {P}.retry_admission_operator_policy_applies(admission, "
            f"true) == {b(c['operator_own'])}",
            f"assert {P}.retry_admission_operator_policy_applies(admission, "
            f"false) == {b(c['operator_other'])}",
            f"let lookup = {P}.retry_admission_admitted(admission)",
            f"assert {P}.retry_lookup_install_missing_keys(lookup) == "
            f"{b(c['install_missing'])}",
            f"assert {P}.retry_lookup_repair_missing_sender_key(lookup, "
            f"false) == {b(c['repair_missing'])}",
            f"assert {P}.retry_lookup_repair_missing_sender_key(lookup, "
            f"true) == {b(c['repair_history'])}",
            f"let repair = {P}.retry_rate_admission_admitted("
            f"{P}.retry_lookup_found(lookup, false))",
            f"assert {P}.retry_session_repair_refresh_sender_key(repair) == "
            f"{b(c['refresh'])}",
            f"assert {P}.retry_session_repair_rotate_sender_key(repair, "
            f"false, false) == {b(c['rotate'])}",
            f"assert {P}.retry_session_repair_rotate_sender_key(repair, "
            "true, false) == false",
            f"assert {P}.retry_session_repair_rotate_sender_key(repair, "
            "false, true) == false",
            f"let history = {P}.retry_rate_admission_admitted("
            f"{P}.retry_lookup_found(lookup, true))",
            f"assert {P}.retry_session_repair_refresh_sender_key(history) == "
            f"{b(c['refresh_history'])}",
            f"assert {P}.retry_session_repair_rotate_sender_key(history, "
            "false, false) == false",
            f"assert {P}.RetransmissionRoute.code("
            f"{P}.retry_publication_route("
            f"{P}.retry_session_repair_reconciled(repair))) == "
            f"{q(c['route'])}",
        ]
    if kind == "10g.retry_admission":
        lines = []
        for route in ("Direct", "Group", "Status", "BroadcastList"):
            lines += [
                f"assert {P}.retransmission_route_device_checked("
                f"{P}.RetransmissionRoute.{route}, false, false).is_none()",
                f"assert {P}.retransmission_route_device_checked("
                f"{P}.RetransmissionRoute.{route}, false, true).is_none()",
                f"assert {P}.retransmission_route_device_checked("
                f"{P}.RetransmissionRoute.{route}, true, false).is_some()",
            ]
        lines += [
            f"assert {P}.should_drop_unknown_device_retry(true, false)",
            f"assert {P}.should_drop_unknown_device_retry(false, true) "
            "== false",
        ]
        return lines
    if kind == "10g.patch_name":
        c = fx["sync"]["patch_names"][case]
        return [
            f"assert {P}.WAPatchName.code({P}.WAPatchName.{c['name']}) == "
            f"{q(c['name'])}",
            f"assert {P}.WAPatchName.as_str({P}.WAPatchName.{c['name']}) == "
            f"{q(c['wire'])}",
            f"assert {P}.WAPatchName.reservation_rank("
            f"{P}.WAPatchName.{c['name']}) == {c['rank']}",
            f"assert {P}.wa_patch_name_parse({q(c['wire'])}) == "
            f"{P}.WAPatchName.{c['name']}",
        ]
    if kind == "10g.sync_scope":
        c = fx["sync"]["scope"][case]
        scope = (f"{P}.SyncScope {{ generation: {c['generation']}, "
                 f"deadline_ms: {opt_u64(c['deadline'])} }}")
        expr = f"{P}.sync_scope_admits({scope}, {c['at']}, {c['now']})"
        return [
            f"let scope = {scope}",
            f"assert {outcome(expr, 'ScopeLost')} == {q(c['want'])}",
            f"assert {P}.sync_scope_remaining_ms(scope, {c['now']}) == "
            f"{opt_u64(c['remaining'])}",
            f"assert {P}.sync_scope_is_bootstrap(scope) == "
            f"{b(c['bootstrap'])}",
        ]
    if kind == "10g.sync_scope_rebind":
        return [
            f"let scope = {P}.SyncScope {{ generation: 3, "
            "deadline_ms: Option.Some(1000) }",
            f"let moved = {P}.sync_scope_rebind(scope, 3)",
            "assert moved.1 == false",
            "assert moved.0.generation == 3",
            f"let moved = {P}.sync_scope_rebind(moved.0, 4)",
            "assert moved.1",
            "assert moved.0.generation == 4",
            f"assert {P}.ScopeLost.code({P}.ScopeLost.Retired) == \"Retired\"",
            f"assert {P}.SyncOutcome.code({P}.SyncOutcome.Deferred) == "
            "\"Deferred\"",
        ]
    if kind == "10g.reservation":
        c = fx["sync"]["reservation"][case]
        want = ("Option.None" if c["want"] is None
                else f"Option.Some({P}.ReservationSkip.{c['want']})")
        return [
            f"assert {P}.reservation_wait_blocked_by("
            f"{P}.ReservationWait.{c['wait']}, {P}.SyncHolder.{c['holder']})"
            f" == {want}"]
    if kind == "10g.sync_outcome":
        c = fx["sync"]["outcome"][case]

        def names(values):
            return "[" + ", ".join(
                f"{P}.WAPatchName.{v}" for v in values) + "]"

        return [
            f"let outcome = {P}.BatchedSyncOutcome {{ "
            f"synced: {names(c['synced'])}, fatal: {names(c['fatal'])}, "
            f"retryable: {names(c['retryable'])}, "
            f"skipped: {names(c['skipped'])}, "
            f"reached_server: {b(c['reached'])} }}",
            f"assert {P}.batched_sync_outcome_reached_server(outcome) == "
            f"{b(c['reached'])}",
            f"assert {P}.str_list_join({P}.patch_name_codes("
            f"{P}.batched_sync_outcome_unsynced(outcome)), \",\") == "
            f"{q(','.join(c['unsynced']))}",
            f"assert {P}.batched_sync_outcome_all_synced(outcome) == "
            f"{b(c['all_synced'])}",
            f"let plan = {P}.critical_sync_plan_from_outcome(outcome)",
            f"assert {P}.str_list_join({P}.patch_name_codes(plan.retry), "
            f"\",\") == {q(','.join(c['plan_retry']))}",
            f"assert plan.stranded == {b(c['stranded'])}",
            f"assert {P}.critical_sync_plan_outstanding(plan) == "
            f"{b(c['outstanding'])}",
        ]
    if kind == "10g.sync_all_retryable":
        return [
            f"let outcome = {P}.batched_sync_outcome_all_retryable(["
            f"{P}.WAPatchName.Regular, {P}.WAPatchName.RegularHigh])",
            f"assert {P}.str_list_join({P}.patch_name_codes("
            "outcome.retryable), \",\") == \"Regular,RegularHigh\"",
            f"assert {P}.batched_sync_outcome_all_synced(outcome) == false",
            f"let noted = {P}.batched_sync_outcome_note_reached_server(outcome)",
            f"assert {P}.batched_sync_outcome_reached_server(noted)",
            f"let request = {P}.batched_sync_request_default()",
            "assert request.rebuild == false",
            "assert request.wait_for_holder == false",
            f"assert {P}.StandDown.code({P}.StandDown.Done) == \"Done\"",
            f"assert {P}.StandDown.code({P}.StandDown.Declined("
            f"{P}.ScopeLost.Expired)) == \"Declined\"",
        ]
    if kind == "10g.sync_backoff":
        c = fx["sync"]["backoff"][case]
        return [f"assert {P}.sync_retry_backoff_ms({c['attempts']}) == "
                f"{c['want']}"]
    if kind == "10g.sync_budget":
        c = fx["sync"]["budget"][case]
        lines = [f"let budget = {P}.retry_budget_default()"]
        for delay in c["delays"]:
            lines += [
                f"let stepped = {P}.retry_budget_next_delay_ms(budget)",
                "budget = stepped.0",
                f"assert stepped.1 == Option.Some({delay})",
            ]
            if c["record_each"]:
                lines.append(
                    f"budget = {P}.retry_budget_record_attempt(budget)")
        lines.append(
            f"assert {P}.retry_budget_attempts(budget) == "
            f"{c['attempts_after']}")
        if c["record_each"]:
            lines += [
                f"let stepped = {P}.retry_budget_next_delay_ms(budget)",
                "assert stepped.1.is_none()",
            ]
        return lines
    if kind == "10g.unaccounted":
        c = fx["sync"]["unaccounted"][case]
        want = ("Option.None" if c["want"] is None
                else f"Option.Some({P}.Unaccounted.{c['want']})")
        return [
            f"assert {P}.unaccounted_for({b(c['responded'])}, "
            f"{b(c['answered'])}) == {want}"]
    if kind == "10g.key_retry":
        c = fx["sync"]["key_retry"][case]
        return [f"assert {P}.initial_key_retry_ms({c['timeout']}) == "
                f"{c['initial']}"]
    if kind == "10g.key_retry_next":
        c = fx["sync"]["key_retry_next"][case]
        return [f"assert {P}.next_key_retry_ms({c['previous']}) == "
                f"{c['want']}"]
    if kind == "10g.bootstrap":
        c = fx["sync"]["bootstrap"][case]
        return [
            f"let state = {P}.bootstrap_state_from_word({c['word']})",
            f"assert {P}.bootstrap_state_word(state) == {c['word']}",
            f"assert {P}.bootstrap_state_is_armed(state) == {b(c['armed'])}",
            f"assert {P}.bootstrap_state_is_armed("
            f"{P}.bootstrap_state_new(true))",
            f"assert {P}.bootstrap_state_is_armed("
            f"{P}.bootstrap_state_new(false)) == false",
        ]
    if kind == "10g.bootstrap_arm":
        c = fx["sync"]["bootstrap_arm"][case]
        return [
            f"assert {P}.bootstrap_state_word({P}.bootstrap_state_arm_for_pairing("
            f"{P}.bootstrap_state_from_word({c['word']}), {c['current']})) "
            f"== {c['want']}"]
    if kind == "10g.bootstrap_settle":
        c = fx["sync"]["bootstrap_settle"][case]
        expr = (f"{P}.bootstrap_state_settle("
                f"{P}.bootstrap_state_from_word({c['word']}), "
                f"{c['generation']}, {b(c['outstanding'])})")
        if c["want"] is None:
            return [f"assert {expr}.is_none()"]
        return [
            f"let settled = {expr}",
            "assert settled.is_some()",
            f"assert {P}.bootstrap_state_word(settled ?? "
            f"{P}.bootstrap_state_new(false)) == {c['want']}",
        ]
    if kind == "10g.collection_retry":
        return [
            f"let state = {P}.collection_retry_state_new("
            f"{P}.SyncSettles.InitialSync, false)",
            f"let scope = {P}.SyncScope {{ generation: 1, "
            "deadline_ms: Option.None }",
            f"let rebound = {P}.collection_retry_state_rebind(state, scope, 1)",
            "assert rebound.2 == false",
            "state = rebound.0",
            "scope = rebound.1",
            f"let outcome = {P}.BatchedSyncOutcome {{ synced: [], fatal: [], "
            f"retryable: [{P}.WAPatchName.Regular], skipped: [], "
            "reached_server: true }",
            f"let observed = {P}.collection_retry_state_observe(state, outcome)",
            "state = observed.0",
            f"assert {P}.RetryProgress.code(observed.1) == \"Pending\"",
            f"let outcome = {P}.BatchedSyncOutcome {{ synced: [], "
            f"fatal: [{P}.WAPatchName.Regular], retryable: [], "
            "skipped: [], reached_server: true }",
            f"let observed = {P}.collection_retry_state_observe(state, outcome)",
            "state = observed.0",
            f"assert {P}.RetryProgress.code(observed.1) == \"Complete\"",
            f"assert {P}.retry_progress_bootstrap_outstanding(observed.1) "
            "== Option.Some(true)",
            f"assert {P}.collection_retry_state_stranded(state)",
            f"let rebound = {P}.collection_retry_state_rebind(state, scope, 2)",
            "assert rebound.2",
            "state = rebound.0",
            f"let observed = {P}.collection_retry_state_observe(state, "
            f"{P}.batched_sync_outcome_default())",
            f"assert {P}.retry_progress_bootstrap_outstanding(observed.1)"
            ".is_none()",
            f"let absorbed = {P}.collection_retry_state_absorb(observed.0, "
            f"{P}.SyncSettles.InitialSync, false)",
            f"let observed = {P}.collection_retry_state_observe(absorbed, "
            f"{P}.batched_sync_outcome_default())",
            f"assert {P}.retry_progress_bootstrap_outstanding(observed.1) "
            "== Option.Some(true)",
        ]
    if kind == "10g.disposition":
        c = fx["sync"]["disposition"][case]
        if c["kind"] == "Conflict":
            error = (f"{P}.CollectionSyncErrorKind.Conflict("
                     f"{b(c['has_more'])})")
        else:
            error = f"{P}.CollectionSyncErrorKind.{c['kind']}"
        return [
            f"assert {P}.CollectionDisposition.code("
            f"{P}.collection_disposition_from_error({error}, "
            f"{b(c['baseline'])})) == {q(c['want'])}"]
    if kind == "10g.recovery_admit":
        c = fx["sync"]["recovery_admit"][case]
        expr = f"{P}.recovery_collection_admit({P}.WAPatchName.{c['name']})"
        return [f"assert {outcome(expr, 'SnapshotRecoveryRefusal')} == "
                f"{q(c['want'])}"]
    if kind == "10g.recovery_records":
        c = fx["sync"]["recovery_records"][case]
        expr = (f"{P}.recovery_collection_admit_records("
                f"{P}.recovery_collection_admit({P}.WAPatchName.Regular)?, "
                f"{c['count']}, {c['allowed']})")
        return [f"assert {outcome(expr, 'SnapshotRecoveryRefusal')} == "
                f"{q(c['want'])}"]
    if kind == "10g.recovery_request":
        c = fx["sync"]["recovery_request"][case]
        error = ("Option.None" if c["error"] is None else
                 f"Option.Some({P}.SyncSnapshotError.{c['error']})")
        return [
            f"assert {P}.RecoveryRequest.code({P}.recovery_request_for_error("
            f"{P}.WAPatchName.{c['name']}, {error})) == {q(c['want'])}"]
    if kind == "10g.rollout":
        c = fx["sync"]["rollout"][case]
        return [
            f"assert {P}.recovery_request_allowed_by_rollout("
            f"{opt_str(c['value'])}) == {b(c['want'])}"]
    if kind == "10g.pagination":
        return [
            f"let page = {P}.pagination_default()",
            f"let stepped = {P}.pagination_next_page(page)",
            "page = stepped.0",
            "assert stepped.1 == Option.Some(1)",
            "for i in 0..499 {",
            f"    let stepped = {P}.pagination_next_page(page)",
            "    page = stepped.0",
            "    assert stepped.1.is_some()",
            "}",
            f"let stepped = {P}.pagination_next_page(page)",
            "assert stepped.1.is_none()",
            "assert page.pages == 500",
        ]
    raise KeyError(kind)


def gen_flush_engine(c) -> list[str]:
    def prekeys_lit(prekeys):
        parts = []
        for item in prekeys:
            parts.append(
                f"{P}.ConsumedPrekeyIntent {{ prekey: "
                f"{P}.ConsumedPrekey.{item['kind']}({item['id']}), "
                f"address: {q(item['address'])}, "
                f"intent_current: {b(item['current'])} }}")
        return "[" + ", ".join(parts) + "]"

    failures = "[" + ", ".join(q(f) for f in c["failures"]) + "]"
    rows = "[" + ", ".join(
        f"{P}.FlushSessionRow {{ address: {q(r['address'])}, "
        f"decodes: {b(r['decodes'])} }}" for r in c["rows"]) + "]"
    return [
        f"let script = {P}.FlushBackendScript {{ failures: {failures}, "
        f"rows: {rows}, error_message: \"backend down\" }}",
        f"let cell = {P}.flush_backend_memory(script)",
        "defer std.sync.Shared.release_mutex(move cell)",
        f"provide {{ {P}.SignalFlushBackend.Memory(cell.share()) }} {{",
        f"    let result = {P}.signal_flush_engine("
        f"{records_lit(c['sessions'])}, {records_lit(c['identities'])}, "
        f"{records_lit(c['sender'])}, {prekeys_lit(c['prekeys'])})",
        f"    assert {P}.flush_records_summary(result.sessions) == "
        f"{q(c['want_sessions'])}",
        f"    assert {P}.flush_records_summary(result.identities) == "
        f"{q(c['want_identities'])}",
        f"    assert {P}.flush_records_summary(result.sender_keys) == "
        f"{q(c['want_sender'])}",
        f"    assert {P}.str_list_join(result.deleted_acked, \",\") == "
        f"{q(c['acked'])}",
        f"    assert {P}.u64_list_join(result.retired_classic, \",\") == "
        f"{q(c['retired_classic'])}",
        f"    assert {P}.u64_list_join(result.retired_kyber, \",\") == "
        f"{q(c['retired_kyber'])}",
        f"    assert {P}.consumed_prekey_intents_summary("
        f"result.remaining_prekeys) == {q(c['remaining'])}",
        f"    assert fx_opt_str(result.error) == "
        f"{q(c['error'] or '<none>')}",
        "}",
        f"assert {P}.str_list_join({P}.flush_backend_calls(cell), \",\") == "
        f"{q(c['calls'])}",
    ]


def lifecycle_step(step: str) -> tuple[str, list[str]]:
    """Return (fallible expression or '', lines) for one scenario step."""
    name, _, arg = step.partition(":")
    simple = {
        "stop_driving": f"{P}.lifecycle_stop_driving(state)",
        "retire": f"{P}.lifecycle_retire_transport(state)",
        "invalidate": f"{P}.lifecycle_invalidate_authentication(state)",
        "clear_readiness": f"{P}.lifecycle_clear_readiness(state)",
        "forbid": f"{P}.lifecycle_forbid_reconnect(state)",
        "expect": f"{P}.lifecycle_expect_disconnect(state)",
        "clear_expect": f"{P}.lifecycle_clear_expected_disconnect(state)",
        "intentional": f"{P}.lifecycle_request_intentional_disconnect(state)",
        "mark_unexpected": f"{P}.lifecycle_mark_unexpected_close(state)",
        "forfeit": f"{P}.lifecycle_forfeit_stability_anchor(state)",
        "reset_backoff": f"{P}.lifecycle_reset_backoff(state)",
        "shutdown": f"{P}.lifecycle_shutdown(state)",
        "mark_pause_exit": f"{P}.lifecycle_mark_pause_exit_pending(state)",
    }
    if name in simple:
        return "", [f"state = {simple[name]}"]
    if name in ("drive_sup", "drive_direct"):
        kind = "Supervisor" if name == "drive_sup" else "DirectReader"
        expr = f"{P}.lifecycle_start_drive(state, {P}.DriveKind.{kind})"
        return expr, ["lease_old = lease", "state = stepped.0",
                      "lease = stepped.1"]
    if name == "release":
        return "", [f"let stepped = {P}.lifecycle_release_drive(state, lease)",
                    "state = stepped.0",
                    "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "release_old":
        return "", [
            f"let stepped = {P}.lifecycle_release_drive(state, lease_old)",
            "state = stepped.0",
            "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "cancel_drive":
        return "", [f"let stepped = {P}.lifecycle_cancel_drive(state, lease)",
                    "state = stepped.0",
                    "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "begin_attempt":
        expr = f"{P}.lifecycle_begin_attempt(state)"
        return expr, ["attempt_old = attempt", "state = stepped.0",
                      "attempt = stepped.1"]
    if name == "transport_opened":
        expr = f"{P}.lifecycle_transport_opened(state, attempt)"
        return expr, ["state = stepped"]
    if name == "handshake":
        expr = f"{P}.lifecycle_handshake_ready(state, attempt)"
        return expr, ["state = stepped.0", "last = \"${stepped.1}\""]
    if name == "finish_attempt":
        return "", [
            f"let stepped = {P}.lifecycle_finish_attempt(state, attempt)",
            "state = stepped.0",
            "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "claim":
        expr = f"{P}.lifecycle_claim_authentication(state)"
        return expr, ["auth_old = auth", "state = stepped.0",
                      "auth = stepped.1"]
    if name == "admit":
        return "", [
            f"let stepped = {P}.lifecycle_admit_authentication(state, auth, "
            f"{arg})",
            "state = stepped.0",
            "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name in ("ready", "ready_old", "abort", "mark_ready"):
        if name == "mark_ready":
            call = f"{P}.lifecycle_mark_ready(state)"
        elif name == "abort":
            call = f"{P}.lifecycle_abort_authentication(state, auth)"
        else:
            ticket = "auth_old" if name == "ready_old" else "auth"
            call = f"{P}.lifecycle_ready(state, {ticket})"
        return "", [f"let stepped = {call}", "state = stepped.0",
                    "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "advance_gen":
        expr = f"{P}.lifecycle_advance_worker_generation(state)"
        return expr, ["state = stepped.0", "last = \"${stepped.1}\""]
    if name == "pause":
        expr = f"{P}.lifecycle_pause(state)"
        return expr, ["state = stepped.0",
                      "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "resume":
        return "", [f"let stepped = {P}.lifecycle_resume(state)",
                    "state = stepped.0",
                    "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "set_reconnect":
        return "", [
            f"let stepped = {P}.lifecycle_set_reconnect(state, "
            f"{'true' if arg == '1' else 'false'})",
            "state = stepped.0",
            "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "consume_intentional":
        return "", [
            f"let stepped = {P}.lifecycle_consume_intentional_disconnect(state)",
            "state = stepped.0",
            "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "consume_pause_exit":
        return "", [
            f"let stepped = {P}.lifecycle_consume_pause_exit_pending(state)",
            "state = stepped.0",
            "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "request_reconnect":
        return "", [
            f"state = {P}.lifecycle_request_reconnect(state, "
            f"{'true' if arg == '1' else 'false'})"]
    if name == "penalty":
        return "", [f"state = {P}.lifecycle_apply_backoff_penalty(state, "
                    f"{arg})"]
    if name == "next":
        expr = f"{P}.lifecycle_next_connection(state, {arg})"
        return expr, [
            "state = stepped.0",
            f"last = {P}.next_connection_summary(stepped.1)",
            f"match {P}.next_connection_backoff_request(stepped.1) {{",
            "    Option.Some(req) => { request = req },",
            "    Option.None => {},",
            "}",
        ]
    if name == "sample":
        expr = f"{P}.lifecycle_sample_backoff(state, request, {arg})"
        return expr, ["state = stepped.0", "last = \"${stepped.1}\""]
    if name in ("transport_lost", "transport_lost_old"):
        ticket = "attempt_old" if name.endswith("_old") else "attempt"
        return "", [
            f"let stepped = {P}.lifecycle_transport_lost(state, "
            f"{P}.attempt_ticket_transport({ticket}))",
            "state = stepped.0",
            "last = if stepped.1 { \"true\" } else { \"false\" }"]
    if name == "take_close":
        return "", [
            f"let stepped = {P}.lifecycle_take_close_cause(state)",
            "state = stepped.0",
            f"last = {P}.CloseCause.code(stepped.1)"]
    if name == "begin_cleanup":
        expr = (f"{P}.lifecycle_begin_cleanup(state, "
                f"{P}.lifecycle_connection_owner(state))")
        return expr, ["cleanup_old = cleanup", "state = stepped.0",
                      "cleanup = stepped.1"]
    if name in ("complete_cleanup", "complete_cleanup_old",
                "cancel_cleanup"):
        ticket = "cleanup_old" if name.endswith("_old") else "cleanup"
        fn = ("lifecycle_cancel_cleanup" if name == "cancel_cleanup"
              else "lifecycle_complete_cleanup")
        return "", [f"let stepped = {P}.{fn}(state, {ticket})",
                    "state = stepped.0",
                    "last = if stepped.1 { \"true\" } else { \"false\" }"]
    raise KeyError(step)


def gen_lifecycle(c) -> list[str]:
    lines = [
        f"let state = {P}.lifecycle_new({P}.ReconnectPolicy.Enabled)",
        "let lease: u64 = 0",
        "let lease_old: u64 = 0",
        f"let attempt = {P}.AttemptTicket {{ id: 0, pause_generation: 0 }}",
        "let attempt_old = attempt",
        "let auth: u64 = 0",
        "let auth_old: u64 = 0",
        f"let cleanup = {P}.CleanupTicket {{ operation: 0, "
        "owner: Option.None }",
        "let cleanup_old = cleanup",
        f"let request = {P}.BackoffRequest {{ serial: 0, "
        "base_millis: 1000, attempt: 0, pause_generation: 0 }",
        "let last = \"\"",
    ]
    for step in c["steps"]:
        if step.startswith("err:"):
            _, inner, code = step.split(":", 2)
            # err:sample:201:InvalidBackoffSample carries its own arg.
            if inner == "sample":
                arg, code = code.split(":", 1)
                inner = f"sample:{arg}"
            expr, _ = lifecycle_step(inner)
            lines += [
                f"let outcome = try {{ let _v = {expr}?; \"ok\" }} catch "
                f"{{ e => {P}.LifecycleError.code(e) }}",
                f"assert outcome == {q(code)}",
            ]
            continue
        expr, body = lifecycle_step(step)
        if expr:
            lines.append(f"let stepped = {expr}?")
        lines += body
    lines.append(
        f"assert {P}.lifecycle_snapshot_summary("
        f"{P}.lifecycle_snapshot(state)) == {q(c['summary'])}")
    if c["last"]:
        lines.append(f"assert last == {q(c['last'])}")
    return lines
