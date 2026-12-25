"""Harness generation for parcel 11 slice 11a crypto/FEC/group kinds."""
from gen_common_11a import P, boolean, format_proj, opt_num, q, spec_expr


def keys_expr(keys) -> str:
    return (f"keys_of({q(keys['cipher_key'])}, {q(keys['salt'])}, "
            f"{q(keys['auth_key'])})")


def gen_crypto_fec(fx, kind, c):
    if kind == "sha1":
        return [f"assert tohex({P}.voip_sha1_digest(hexv({q(c['input'])}))) "
                f"== {q(c['expect'])}"]
    if kind == "hmac_sha1":
        return [f"assert tohex({P}.voip_hmac_sha1(hexv({q(c['key'])}), "
                f"hexv({q(c['input'])}))) == {q(c['expect'])}"]
    if kind == "derive":
        fn = "derive_e2e_keys" if c["kind"] == "e2e" else "derive_srtcp_keys"
        expect = c["expect"]
        proj = ("<none>" if expect is None else
                f"{expect['cipher_key']}|{expect['salt']}|"
                f"{expect['auth_key']}")
        return [f"assert opt_keys_proj({P}.{fn}(hexv({q(c['key'])}), "
                f"{q(c['lid'])})) == {q(proj)}"]
    if kind == "iv":
        return [f"assert tohex({P}.build_e2e_rtp_iv(hexv({q(c['salt'])}), "
                f"{c['ssrc']}, {c['roc']}, {c['seq']})) "
                f"== {q(c['expect'])}"]
    if kind == "crypt":
        return [f"assert tohex({P}.crypt_payload({keys_expr(fx['keys'])}, "
                f"{c['ssrc']}, {c['seq']}, {c['roc']}, "
                f"hexv({q(c['input'])}))) == {q(c['expect'])}"]
    if kind == "srtcp_protect":
        lines = [
            f"let keys = {keys_expr(fx['srtcp_keys'])}",
            f"let protected = {P}.protect_srtcp(keys, {c['ssrc']}, "
            f"{c['index']}, hexv({q(c['input'])}))",
            f"assert tohex(protected) == {q(c['expect'])}",
        ]
        rt = c["roundtrip"]
        if rt is None:
            lines.append(
                f"assert {P}.unprotect_srtcp(keys, {c['ssrc']}, "
                "protected).is_none()")
        else:
            lines.append(
                f"let back = {P}.unprotect_srtcp(keys, {c['ssrc']}, "
                "protected)")
            lines.append(
                "assert match back { Option.Some(v) => "
                f"tohex(v.0) == {q(rt['packet'])} && v.1 == {rt['index']}, "
                "Option.None => false }")
        return lines
    if kind == "srtcp_unprotect":
        lines = [
            f"let back = {P}.unprotect_srtcp({keys_expr(fx['srtcp_keys'])}, "
            f"{c['ssrc']}, hexv({q(c['input'])}))"]
        if c["expect"] is None:
            lines.append("assert back.is_none()")
        else:
            lines.append(
                "assert match back { Option.Some(v) => "
                f"tohex(v.0) == {q(c['expect']['packet'])} && "
                f"v.1 == {c['expect']['index']}, Option.None => false }}")
        return lines
    if kind == "warp":
        auth = fx["keys"]["auth_key"]
        lines = [
            f"let auth = hexv({q(auth)})",
            f"assert tohex({P}.compute_warp_mi_tag(auth, "
            f"hexv({q(c['input'])}), {c['roc']})) == {q(c['tag'])}",
            f"assert tohex({P}.append_warp_mi_tag(hexv({q(c['input'])}), "
            f"auth, {c['roc']}, {c['tag_len']})) == {q(c['appended'])}",
        ]
        tag = c["tag"][:c["tag_len"] * 2] if c["verify_ok"] else c["tag"][:8]
        lines.append(
            f"assert {P}.verify_warp_mi_tag(auth, hexv({q(c['input'])}), "
            f"{c['roc']}, {c['tag_len']}, hexv({q(tag)})) "
            f"== {boolean(c['verify_ok'])}")
        return lines
    if kind == "roc_send":
        lines = [f"let tracker = {P}.roc_tracker_new()",
                 "let advances = \"\""]
        for i, seq in enumerate(c["seqs"]):
            lines.append(f"let step = {P}.roc_tracker_advance(tracker, {seq})")
            lines.append("tracker = step.0")
            if i:
                lines.append('advances.push(",")')
            lines.append('advances.push("${step.1}")')
        expect = ",".join(str(v) for v in c["expect"]["advance"])
        lines.append(f"assert advances == {q(expect)}")
        lines.append("let ofs = \"\"")
        for i, seq in enumerate(c["seqs"]):
            if i:
                lines.append('ofs.push(",")')
            lines.append(
                f'ofs.push("${{{P}.roc_tracker_roc_of(tracker, {seq})}}")')
        expect_of = ",".join(str(v) for v in c["expect"]["roc_of"])
        lines.append(f"assert ofs == {q(expect_of)}")
        lines.append(f"assert {P}.roc_tracker_roc(tracker) == "
                     f"{c['expect']['roc']}")
        return lines
    if kind == "roc_recv":
        lines = [f"let tracker = {P}.recv_roc_tracker_new()",
                 "let estimates = \"\""]
        for i, (seq, commit) in enumerate(c["events"]):
            lines.append(
                f"let v = {P}.recv_roc_tracker_estimate(tracker, {seq})")
            if i:
                lines.append('estimates.push(",")')
            lines.append('estimates.push("${v}")')
            if commit:
                lines.append(
                    f"tracker = {P}.recv_roc_tracker_commit(tracker, v, "
                    f"{seq})")
        expect = ",".join(str(v) for v in c["expect"]["estimates"])
        lines.append(f"assert estimates == {q(expect)}")
        lines.append(f"assert {P}.recv_roc_tracker_roc(tracker) == "
                     f"{c['expect']['roc']}")
        return lines
    if kind == "fec_header":
        h = c["header"]
        lines = [
            f"let header = {P}.FecHeader {{ padding: {boolean(h['padding'])}, "
            f"extension: {boolean(h['extension'])}, "
            f"csrc_count: {h['csrc_count']}, marker: {boolean(h['marker'])}, "
            f"payload_type: {h['payload_type']}, length: {h['length']}, "
            f"timestamp: {h['timestamp']}, "
            f"protected_ssrc: {h['protected_ssrc']}, "
            f"sequence_base: {h['sequence_base']}, "
            f"mask_lo: {h['mask_lo']}, mask_hi: {h['mask_hi']} }}"]
        if c["expect"] is None:
            lines.append(f"assert {P}.fec_header_encode(header).is_none()")
            lines.append(f"assert {P}.fec_header_byte_len(header).is_none()")
        else:
            lines.append(
                f"assert opt_hex({P}.fec_header_encode(header)) == "
                f"{q(c['expect']['encoded'])}")
            lines.append(
                f"assert opt_num({P}.fec_header_byte_len(header)) == "
                f"{c['expect']['byte_len']}")
            protected = ",".join(str(v) for v in c["expect"]["protected"])
            lines.append(
                f"assert nums_proj({P}.fec_header_protected(header)) == "
                f"{q(protected)}")
        return lines
    if kind == "fec_parse":
        lines = [f"let parsed = {P}.fec_header_parse(hexv({q(c['input'])}))"]
        if c["expect"] is None:
            lines.append("assert parsed.is_none()")
            return lines
        e = c["expect"]
        proj = "|".join([
            str(e["padding"]).lower(), str(e["extension"]).lower(),
            str(e["csrc_count"]), str(e["marker"]).lower(),
            str(e["payload_type"]), str(e["length"]), str(e["timestamp"]),
            str(e["protected_ssrc"]), str(e["sequence_base"]),
            str(e["mask_lo"]), str(e["mask_hi"]), str(e["header_len"]),
            ",".join(str(v) for v in e["protected"])])
        lines.append(
            "let proj = match parsed { Option.Some(v) => "
            "\"${v.0.padding}|${v.0.extension}|${v.0.csrc_count}|"
            "${v.0.marker}|${v.0.payload_type}|${v.0.length}|"
            "${v.0.timestamp}|${v.0.protected_ssrc}|${v.0.sequence_base}|"
            "${v.0.mask_lo}|${v.0.mask_hi}|${v.1}|"
            f"${{nums_proj({P}.fec_header_protected(v.0))}}\", "
            "Option.None => \"<none>\" }")
        lines.append(f"assert proj == {q(proj)}")
        return lines
    if kind == "fec_encode":
        lines = ["let packets: Vec<Vec<u8>> = []"]
        for spec in c["specs"]:
            lines.append(f"packets.push({spec_expr(spec)})")
        expect = "<none>" if c["expect"] is None else c["expect"]
        lines.append(
            f"assert opt_hex({P}.encode_fec_payload(packets)) == {q(expect)}")
        return lines
    if kind == "fec_recover":
        lines = ["let packets: Vec<Vec<u8>> = []"]
        for spec in c["specs"]:
            lines.append(f"packets.push({spec_expr(spec)})")
        lines.append(
            f"let payload = match {P}.encode_fec_payload(packets) {{ "
            "Option.Some(v) => v, Option.None => [] }")
        lines.append("let received: Vec<Vec<u8>> = []")
        for i, spec in enumerate(c["specs"]):
            if i not in c["lost"]:
                lines.append(f"received.push({spec_expr(spec)})")
        for i in c["duplicates"]:
            lines.append(f"received.push({spec_expr(c['specs'][i])})")
        expect = "<none>" if c["expect"] is None else c["expect"]
        lines.append(
            f"assert opt_hex({P}.recover_packet(payload, received)) == "
            f"{q(expect)}")
        return lines
    if kind == "fec_sender":
        cfg = c["config"]
        lines = [
            f"let config = {P}.VideoFecConfig {{ "
            f"enabled: {boolean(cfg['enabled'])}, "
            f"clean_group: {cfg['clean_group']}, "
            f"lossy_group: {cfg['lossy_group']}, "
            f"loss_threshold: {cfg['loss_threshold']}, "
            f"clean_interleave: {cfg['clean_interleave']}, "
            f"lossy_interleave: {cfg['lossy_interleave']} }}",
            f"let sender = {P}.video_fec_sender_new(config)"]
        if c["loss"] is not None:
            lines.append(
                f"sender = {P}.video_fec_sender_observe_loss(sender, "
                f"{c['loss']})")
        lines.append(f"let sequence = {c['first']}")
        lines.append("let groups = \"\"")
        lines.append("let group_count: u64 = 0")
        for frame, count in enumerate(c["frames"]):
            lines.append(
                f"sender = {P}.video_fec_sender_begin_access_unit(sender, "
                f"{count})")
            for i in range(count):
                marker = boolean(i + 1 == count)
                lines.append(
                    f"let packet = video_packet(sequence, {frame}, "
                    f"{marker}, 200, {0x2DA04DD6})")
                lines.append("sequence = (sequence + 1) & 65535")
                lines.append(
                    f"let step = {P}.video_fec_sender_push(sender, packet)")
                lines.append("sender = step.0")
                lines.append("for r in 0..step.1.len() {")
                lines.append(
                    f"    let parsed = {P}.fec_header_parse(step.1[r])")
                lines.append(
                    "    match parsed { Option.Some(v) => {")
                lines.append(
                    "        if group_count > 0 { groups.push(\";\") }")
                lines.append(
                    f"        groups.push(nums_proj("
                    f"{P}.fec_header_protected(v.0)))")
                lines.append("        group_count += 1")
                lines.append("    }")
                lines.append("    Option.None => {},")
                lines.append("    }")
                lines.append("}")
        expect_groups = ";".join(
            ",".join(str(v) for v in group)
            for group in c["expect"]["groups"])
        lines.append(f"assert groups == {q(expect_groups)}")
        lines.append(f"assert {P}.video_fec_sender_depth(sender) == "
                     f"{c['expect']['depth']}")
        lines.append(f"assert {P}.video_fec_sender_span_size(sender) == "
                     f"{c['expect']['span_size']}")
        lines.append(f"assert {P}.video_fec_sender_group_size(sender) == "
                     f"{c['expect']['group_size']}")
        lines.append(f"assert {P}.video_fec_sender_span_count(sender) == "
                     f"{c['expect']['span_count']}")
        plan = ",".join(str(v) for v in c["expect"]["plan"])
        lines.append(f"assert nums_proj({P}.video_fec_sender_plan(sender)) "
                     f"== {q(plan)}")
        return lines
    if kind == "fec_receive":
        return gen_fec_receive(c)
    if kind == "group_mixer":
        return gen_group_mixer(c)
    if kind == "group_framer":
        lines = [f"let framer = {P}.participant_audio_framer_new()",
                 "let outcomes = \"\""]
        for i, count in enumerate(c["counts"]):
            lines.append(
                f"let step = {P}.participant_audio_framer_push(framer, "
                f"pcm(7, {count}))")
            lines.append("framer = step.0")
            if i:
                lines.append('outcomes.push(",")')
            lines.append(
                "outcomes.push(match step.1 { Option.Some(frame) => "
                "\"${frame.len()}\", Option.None => \"-\" })")
        expect = ",".join("-" if v is None else str(v)
                          for v in c["expect"]["outcomes"])
        lines.append(f"assert outcomes == {q(expect)}")
        lines.append(
            f"assert {P}.participant_audio_framer_len(framer) == "
            f"{c['expect']['len']}")
        return lines
    raise ValueError(f"unknown check kind {kind}")


def gen_extra(kind, c):
    if kind == "audio_config":
        exprs = {
            "mlow_pcm": f"{P}.audio_config_mlow_pcm()",
            "opus_pcm": f"{P}.audio_config_opus_pcm()",
            "default": f"{P}.audio_config_default()",
            "encoded_mlow": f"{P}.audio_config_encoded(format_of(\"mlow\"))",
            "encoded_opus_rfc48":
                f"{P}.audio_config_encoded(format_of(\"opus_rfc48\"))",
        }
        if c["kind"] in exprs:
            expect = format_proj(c["expect"][0]) + "|" + c["expect"][1]
            return [
                f"let config = {exprs[c['kind']]}",
                "let proj = \"${format_proj(config.format)}|"
                f"${{{P}.audio_io_code(config.io)}}\"",
                f"assert proj == {q(expect)}",
            ]
        if c["kind"] == "neutral_valid":
            expect = format_proj(c["expect"][0]) + "|" + c["expect"][1]
            return [
                f"let config = {P}.audio_config_from_neutral("
                f"format_of(\"opus\"), {P}.AudioIo.Encoded)",
                "let proj = match config { Option.Some(v) => "
                "\"${format_proj(v.format)}|"
                f"${{{P}.audio_io_code(v.io)}}\", "
                "Option.None => \"<none>\" }",
                f"assert proj == {q(expect)}",
            ]
        return [
            "let format = format_of(\"mlow\")",
            "format.channels = 0",
            f"assert {P}.audio_config_from_neutral(format, "
            f"{P}.AudioIo.Pcm).is_none()",
        ]
    if kind == "error_taxonomy":
        exprs = {
            "foreign_invalid": (
                f"{P}.foreign_codec_error_code({P}.ForeignCodecError.InvalidPayload)",
                f"{P}.foreign_codec_error_message({P}.ForeignCodecError.InvalidPayload)"),
            "foreign_frame": (
                f"{P}.foreign_codec_error_code({P}.ForeignCodecError.BadFrameSize)",
                f"{P}.foreign_codec_error_message({P}.ForeignCodecError.BadFrameSize)"),
            "group_forwarding": (
                f"{P}.GroupForwardingError.code({P}.GroupForwardingError.MalformedEnvelope)",
                f"{P}.GroupForwardingError.message({P}.GroupForwardingError.MalformedEnvelope)"),
        }
        code, message = exprs[c["kind"]]
        return [f"assert \"${{{code}}}|${{{message}}}\" == {q(c['expect'])}"]
    if kind == "derive_raw":
        fn = ("derive_e2e_keys_from_raw" if c["kind"] == "e2e"
              else "derive_srtcp_keys_from_raw")
        expect = c["expect"]
        proj = ("<none>" if expect is None else
                f"{expect['cipher_key']}|{expect['salt']}|"
                f"{expect['auth_key']}")
        return [f"assert opt_keys_proj({P}.{fn}(hexv({q(c['key'])}), "
                f"{q(c['lid'])})) == {q(proj)}"]
    raise ValueError(f"unknown extra kind {kind}")


def gen_fec_receive(c):
    ssrc = 0x12345678
    lines = [f"let state = {P}.inbound_fec_new()", "let released = \"\""]
    for i, event in enumerate(c["events"]):
        if i:
            lines.append('released.push("|")')
        if event["op"] == "arrive":
            body = event.get("body", 20)
            lines.append(
                f"let step = {P}.inbound_fec_arrive(state, {event['now']}, "
                f"{event['seq']}, video_packet({event['seq']}, 9000, "
                f"false, {body}, {ssrc}))")
            lines.append("state = step.0")
            lines.append("released.push(released_proj(step.1))")
        elif event["op"] == "repair":
            lines.append("let packets: Vec<Vec<u8>> = []")
            for seq, body in event["specs"]:
                lines.append(
                    f"packets.push(video_packet({seq}, 9000, false, "
                    f"{body}, {ssrc}))")
            lines.append(
                f"let payload = match {P}.encode_fec_payload(packets) {{ "
                "Option.Some(v) => v, Option.None => [] }")
            lines.append(
                f"let step = {P}.inbound_fec_repair(state, {event['now']}, "
                f"{ssrc}, payload)")
            lines.append("state = step.0")
            lines.append("released.push(released_proj(step.1))")
        elif event["op"] == "poll":
            lines.append(
                f"let step = {P}.inbound_fec_poll(state, {event['now']})")
            lines.append("state = step.0")
            lines.append("released.push(released_proj(step.1))")
        elif event["op"] == "reset":
            lines.append(f"state = {P}.inbound_fec_reset(state)")
    expect_released = "|".join(
        ";".join(f"{seq}:{str(rebuilt).lower()}" for seq, rebuilt in out)
        for out in c["expect"]["released"])
    lines.append(f"assert released == {q(expect_released)}")
    stats = c["expect"]["stats"]
    keys = ["repairs_received", "packets_recovered", "parity_matched",
            "parity_mismatched", "repairs_insufficient", "repairs_late",
            "recovered_rejected", "gaps_skipped", "packets_skipped",
            "packets_late"]
    lines.append(
        f"assert stats_proj({P}.inbound_fec_stats(state)) == "
        f"{q(','.join(str(stats[k]) for k in keys))}")
    lines.append(
        f"assert opt_num({P}.inbound_fec_expected(state)) == "
        f"{opt_num(c['expect']['expected'])}")
    lines.append(
        f"assert opt_num({P}.inbound_fec_deadline(state)) == "
        f"{opt_num(c['expect']['deadline'])}")
    lines.append(f"assert {P}.inbound_fec_held_len(state) == "
                 f"{c['expect']['held']}")
    lines.append(f"assert {P}.inbound_fec_pending_len(state) == "
                 f"{c['expect']['pending']}")
    return lines


def gen_group_mixer(c):
    lines = [f"let mixer = {P}.participant_audio_mixer_new()",
             "let outcomes = \"\""]
    for i, event in enumerate(c["events"]):
        if i:
            lines.append('outcomes.push("|")')
        if event["op"] == "push":
            lines.append(
                f"let step = {P}.participant_audio_mixer_push(mixer, "
                f"{q(event['who'])}, pcm({event['value']}, "
                f"{event['count']}))")
            lines.append("mixer = step.0")
            lines.append('outcomes.push("${step.1}")')
        elif event["op"] == "mix":
            lines.append(
                f"let step = {P}.participant_audio_mixer_mix_chunk(mixer)")
            lines.append("mixer = step.0")
            lines.append("outcomes.push(chunk_proj(step.1))")
        elif event["op"] == "retain":
            who = ", ".join(q(w) for w in event["who"])
            lines.append(
                f"mixer = {P}.participant_audio_mixer_retain(mixer, "
                f"[{who}])")
            lines.append(
                f"let names = {P}.participant_audio_mixer_participants(mixer)")
            lines.append("names.sort()")
            lines.append("let joined = \"\"")
            lines.append("for n in 0..names.len() {")
            lines.append("    if n > 0 { joined.push(\",\") }")
            lines.append("    joined.push(names[n])")
            lines.append("}")
            lines.append("outcomes.push(joined)")
        elif event["op"] == "reset":
            lines.append(
                f"mixer = {P}.participant_audio_mixer_reset(mixer, "
                f"{q(event['who'])})")
            lines.append(
                f"let names = {P}.participant_audio_mixer_participants(mixer)")
            lines.append("names.sort()")
            lines.append("let joined = \"\"")
            lines.append("for n in 0..names.len() {")
            lines.append("    if n > 0 { joined.push(\",\") }")
            lines.append("    joined.push(names[n])")
            lines.append("}")
            lines.append("outcomes.push(joined)")
    parts = []
    for outcome in c["expect"]["outcomes"]:
        if isinstance(outcome, bool):
            parts.append(str(outcome).lower())
        elif outcome is None:
            parts.append("<none>")
        elif isinstance(outcome, list) and outcome and isinstance(
                outcome[0], str):
            parts.append(",".join(sorted(outcome)))
        elif isinstance(outcome, list):
            parts.append(",".join(str(v) for v in outcome))
        else:
            parts.append(str(outcome))
    lines.append(f"assert outcomes == {q('|'.join(parts))}")
    for who, queued in c["expect"]["queued"].items():
        lines.append(
            f"assert {P}.participant_audio_mixer_queued(mixer, {q(who)}) "
            f"== {queued}")
        lines.append(
            f"assert {P}.participant_audio_mixer_primed(mixer, {q(who)}) "
            f"== {boolean(c['expect']['primed'][who])}")
    return lines


