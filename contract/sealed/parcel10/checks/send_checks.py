#!/usr/bin/env python3
"""Sealed-check generation for parcel 10 slice 10c send kinds."""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def opt_str(v) -> str:
    return "Option.None" if v is None else f"Option.Some({q(v)})"


def jid_lit(j) -> str:
    return (f"{P}.make_jid({q(j['user'])}, {P}.Server.{j['server']}, "
            f"{j['agent']}, {j['device']}, {j['integrator']})")


def opt_jid(j) -> str:
    return "Option.None" if j is None else f"Option.Some({jid_lit(j)})"


def jid_list(items) -> str:
    return "[" + ", ".join(jid_lit(x) for x in items) + "]"


def render_list_asserts(name, expected):
    lines = [f"assert {name}.len() == {len(expected)}"]
    lines += [f"assert {P}.Jid.render({name}[{i}]) == {q(x)}"
              for i, x in enumerate(expected)]
    return lines


OWN = f'{P}.make_jid("10003", {P}.Server.Pn, 0, 1, 0)'
OWN_LID = f'{P}.make_jid("100000000000003", {P}.Server.Lid, 0, 1, 0)'


def gen_send(send, kind, case):
    if kind == "send_constants":
        return [f"assert {P}.ENC_VERSION == \"2\"",
                f"assert {P}.MSG_TYPE_TEXT == \"text\"",
                f"assert {P}.MSG_TYPE_MEDIA == \"media\"",
                f"assert {P}.MSG_TYPE_REACTION == \"reaction\"",
                f"assert {P}.MSG_TYPE_POLL == \"poll\"",
                f"assert {P}.MSG_TYPE_EVENT == \"event\"",
                f"assert {P}.MSG_TYPE_PAY == \"pay\"",
                f"assert {P}.ENC_TYPE_MSG == \"msg\"",
                f"assert {P}.ENC_TYPE_PKMSG == \"pkmsg\"",
                f"assert {P}.ENC_TYPE_SKMSG == \"skmsg\"",
                f"assert {P}.PQ_SESSION_TYPE == \"pq\"",
                f"assert {P}.MAX_RETRY_COUNT == 5",
                f"assert {P}.MIN_RETRY_COUNT_FOR_KEYS == 2",
                f"assert {P}.MIN_RETRY_FOR_BASE_KEY_CHECK == 2",
                f"assert {P}.RECREATE_SESSION_TIMEOUT_SECS == 3600",
                f"assert {P}.MAX_RECEIPT_IDS_PER_STANZA == 256"]
    if kind == "stanza_type":
        c = send["stanza_types"][case]
        return [f"assert {P}.StanzaType.wire({P}.StanzaType.{c['variant']})"
                f" == {q(c['wire'])}",
                f"assert {P}.StanzaType.parse_known({q(c['wire'])})"
                f" == Option.Some({P}.StanzaType.{c['variant']})",
                f"assert {P}.StanzaType.parse_known(\"zz\").is_none()"]
    if kind == "ciphertext_kind":
        c = send["ciphertext"][case]
        if c["enc"] is None:
            return [f"assert {P}.enc_extract({P}.CiphertextKind."
                    f"{c['variant']}).is_none()"]
        return [f"let extracted = {P}.enc_extract({P}.CiphertextKind."
                f"{c['variant']})",
                "assert extracted.is_some()",
                "let pair = match extracted { Option.Some(v) => v, "
                "Option.None => (\"\", false) }",
                f"assert pair.0 == {q(c['enc'])}",
                f"assert pair.1 == {b(c['prekey'])}"]
    if kind == "addressing_mode":
        c = send["addressing"][case]
        return [f"assert {P}.AddressingMode.wire({P}.AddressingMode."
                f"{c['variant']}) == {q(c['wire'])}",
                f"assert {P}.AddressingMode.parse_known({q(c['wire'])})"
                f" == Option.Some({P}.AddressingMode.{c['variant']})",
                f"assert {P}.AddressingMode.parse_or_default(\"zz\")"
                f" == {P}.AddressingMode.Pn"]
    if kind == "message_category":
        c = send["category"][case]
        return [f"assert {P}.MessageCategory.wire({P}.MessageCategory."
                f"{c['variant']}) == {q(c['wire'])}",
                f"assert {P}.message_category_eq({P}.MessageCategory."
                f"parse({q(c['wire'])}), {P}.MessageCategory."
                f"{c['variant']})"]
    if kind == "message_category_other":
        return [f"assert {P}.MessageCategory.wire({P}.MessageCategory."
                "parse(\"group\")) == \"group\"",
                f"assert {P}.message_category_eq({P}.MessageCategory."
                "parse(\"group\"), "
                f"{P}.MessageCategory.Other(\"group\"))",
                f"assert {P}.message_category_eq({P}.MessageCategory."
                f"parse(\"peer\"), {P}.MessageCategory.Peer)"]
    if kind == "recipient_fanout":
        c = send["fanout"][case]
        return [f"let fanout = {P}.RecipientFanout {{ addressed: "
                f"{c['addressed']}, encrypted: {c['encrypted']}, "
                f"skipped_primary: {b(c['skipped_primary'])}, "
                f"had_unregistered_device: {b(c['had_unregistered'])} }}",
                f"assert {P}.RecipientFanout.is_partial(fanout)"
                f" == {b(c['partial'])}",
                f"assert {P}.RecipientFanout.is_partial("
                f"{P}.recipient_fanout_default()) == false"]
    if kind == "send_error":
        c = send["errors"][case]
        args = ", ".join(q(a) if isinstance(a, str) else str(a)
                         for a in c["args"])
        construct = f"{P}.{c['enum']}.{c['variant']}"
        if args:
            construct += f"({args})"
        return [f"let e = {construct}",
                f"assert {P}.{c['enum']}.code(e) == {q(c['variant'])}",
                f"assert {P}.{c['enum']}.message(e) == {q(c['message'])}"]
    if kind == "primary_rejected":
        return [f"let rejected = {P}.primary_device_rejected_new(406)",
                "assert rejected.code == 406",
                f"assert {P}.PrimaryDeviceRejected.message(rejected)"
                " == \"the server rejected the primary device with "
                "code 406\""]
    if kind == "distribution_policy":
        return [f"assert {P}.SenderKeyDistributionPolicy.code("
                f"{P}.sender_key_distribution_policy_default())"
                " == \"BestEffort\"",
                f"assert {P}.SenderKeyDistributionPolicy.code("
                f"{P}.SenderKeyDistributionPolicy.Required)"
                " == \"Required\"",
                f"assert {P}.SenderKeyDistributionPolicy.code("
                f"{P}.SenderKeyDistributionPolicy.PrimaryRequired)"
                " == \"PrimaryRequired\""]
    if kind == "dm_partition":
        c = send["partitions"][case]
        lines = [f"let partitioned = {P}.partition_dm_devices("
                 f"{jid_list(c['devices'])}, {jid_lit(c['own'])}, "
                 f"{opt_jid(c['own_lid'])})",
                 "let valid = partitioned.devices"]
        lines += render_list_asserts("valid", c["valid"])
        lines.append(
            f"let recipients = {P}.partitioned_recipient_devices"
            "(partitioned)")
        lines += render_list_asserts("recipients", c["recipients"])
        lines.append(
            f"let own_other = {P}.partitioned_own_other_devices"
            "(partitioned)")
        lines += render_list_asserts("own_other", c["own_other"])
        return lines
    if kind == "skdm_retain":
        devices = (f"[{P}.make_jid(\"10003\", {P}.Server.Pn, 0, 1, 0), "
                   f"{P}.make_jid(\"10003\", {P}.Server.Pn, 0, 2, 0), "
                   f"{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 99, 0), "
                   f"{P}.make_jid(\"10001\", {P}.Server.Hosted, 0, 0, 0), "
                   f"{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 0, 0)]")
        lines = [f"let kept = {P}.retain_skdm_distribution_targets"
                 f"({devices}, {OWN})"]
        lines += render_list_asserts(
            "kept", ["10003:2@s.whatsapp.net", "10001@s.whatsapp.net"])
        return lines
    if kind == "reportable_retain":
        devices = (f"[{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 0, 0), "
                   f"{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 2, 0), "
                   f"{P}.make_jid(\"10002\", {P}.Server.Pn, 0, 0, 0), "
                   f"{P}.make_jid(\"10002\", {P}.Server.Pn, 0, 3, 0)]")
        encrypted = (f"[{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 2, 0), "
                     f"{P}.make_jid(\"10002\", {P}.Server.Pn, 0, 0, 0)]")
        lines = [f"let kept = {P}.retain_reportable_sender_key_devices"
                 f"({devices}, {encrypted})"]
        lines += render_list_asserts(
            "kept", ["10001:2@s.whatsapp.net", "10002@s.whatsapp.net",
                     "10002:3@s.whatsapp.net"])
        lines += [f"let all = {P}.retain_reportable_sender_key_devices"
                  f"({encrypted}, {encrypted})",
                  "assert all.len() == 2"]
        return lines
    if kind == "group_phash_set":
        c = send["phash_sets"][case]
        lines = [f"let set = {P}.build_group_phash_set"
                 f"({jid_list(c['devices'])}, {jid_lit(c['own'])})"]
        lines += render_list_asserts("set", c["set"])
        lines.append(f"assert {P}.participant_list_hash(set)?"
                     f" == {q(c['phash'])}")
        return lines
    if kind == "participant_hash":
        c = send["hashes"][case]
        return [f"assert {P}.participant_list_hash"
                f"({jid_list(c['devices'])})? == {q(c['phash'])}",
                f"assert {P}.participant_list_hash"
                f"({jid_list(c['devices'])})?.len() == 10"]
    if kind == "bcl_hash":
        devices = send["hashes"][3]["devices"]
        good = send["hashes"][3]["phash"]
        return [f"assert {P}.validate_bcl_hash({jid_list(devices)}, "
                f"{q(good)})",
                f"assert {P}.validate_bcl_hash({jid_list(devices)}, "
                "\"2:zz\") == false",
                f"assert {P}.validate_bcl_hash([], "
                f"{q(send['hashes'][0]['phash'])})"]
    if kind == "group_delta":
        old = (f"[{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 0, 0), "
               f"{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 2, 0)]")
        fresh = (f"[{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 0, 0), "
                 f"{P}.make_jid(\"10001\", {P}.Server.Pn, 0, 3, 0), "
                 f"{P}.make_jid(\"10002\", {P}.Server.Pn, 0, 0, 0), "
                 f"{P}.make_jid(\"10001\", {P}.Server.Lid, 0, 4, 0)]")
        lines = [f"let delta = {P}.group_delta({old}, {fresh})"]
        lines += render_list_asserts("delta", ["10001:3@s.whatsapp.net"])
        return lines
    if kind == "stale_users":
        dist = (f"[{P}.make_jid(\"100000000000001\", {P}.Server.Lid, 0, 0, 0), "
                f"{P}.make_jid(\"100000000000001\", {P}.Server.Lid, 0, 2, 0), "
                f"{P}.make_jid(\"100000000000002\", {P}.Server.Lid, 0, 0, 0)]")
        encrypted = (f"[{P}.make_jid(\"100000000000001\", {P}.Server.Lid, "
                     "0, 2, 0)]")
        aliases = "[(\"100000000000001\", \"10001\"), "
        aliases += "(\"100000000000002\", \"10002\")]"
        return [
            f"let stale = {P}.collect_stale_device_users(Option.Some({dist}), "
            f"{encrypted}, {P}.AddressingMode.Lid, {aliases})",
            "assert stale.len() == 4",
            "assert stale[0] == \"100000000000001\"",
            "assert stale[1] == \"100000000000002\"",
            "assert stale[2] == \"10001\"",
            "assert stale[3] == \"10002\"",
            f"assert {P}.collect_stale_device_users(Option.None, [], "
            f"{P}.AddressingMode.Lid, []).len() == 0",
            f"assert {P}.stale_users_for(false, [], Option.Some({dist}), "
            f"{encrypted}, {P}.AddressingMode.Lid, {aliases}).len() == 0",
            f"let rejected = {P}.stale_users_for(true, "
            f"[{P}.make_jid(\"100000000000002\", {P}.Server.Lid, 0, 0, 0)], "
            f"Option.Some({dist}), {encrypted}, {P}.AddressingMode.Lid, "
            f"{aliases})",
            "assert rejected.len() == 2",
            f"let batch = {P}.stale_users_for(true, [], Option.Some({dist}), "
            f"{encrypted}, {P}.AddressingMode.Pn, {aliases})",
            "assert batch.len() == 2"]
    if kind == "status_participants":
        resolved = (f"[Option.Some({P}.make_jid(\"10001\", {P}.Server.Lid, "
                    "0, 2, 0)), Option.None, "
                    f"Option.Some({P}.make_jid(\"10001\", {P}.Server.Lid, "
                    "0, 3, 0)), "
                    f"Option.Some({P}.make_jid(\"10002\", {P}.Server.Lid, "
                    "0, 0, 0))]")
        lines = [f"let participants = {P}.assemble_status_participants"
                 f"({resolved}, {OWN_LID})?"]
        lines += render_list_asserts(
            "participants",
            ["10001:2@lid", "10002@lid", "100000000000003@lid"])
        lines += [
            f"let with_own = {P}.assemble_status_participants("
            f"[Option.Some({OWN_LID})], {OWN_LID})?",
            "assert with_own.len() == 1",
            f"let empty = try {{ {P}.assemble_status_participants("
            f"[Option.None], {OWN_LID})?.len().to_i64() }} catch "
            f"{{ e => if {P}.StatusRecipientsError.code(e) == \"Empty\" "
            "{ -1 } else { -2 } }",
            "assert empty == -1"]
        return lines
    if kind == "pairwise_route":
        peer = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 2, 0)'
        group = f'{P}.make_jid("120363000000000001", {P}.Server.Group, 0, 0, 0)'
        broadcast = f'{P}.make_jid("10001", {P}.Server.Broadcast, 0, 0, 0)'
        status = f'{P}.make_jid("status", {P}.Server.Broadcast, 0, 0, 0)'
        lines = [
            f"assert {P}.is_pairwise_user({peer})",
            f"assert {P}.is_pairwise_user({group}) == false",
            f"assert {P}.validate_pairwise_retry_route("
            f"{P}.PairwiseRetryDestination.Direct({peer}, Option.None), "
            f"{peer})? == true",
            f"assert {P}.validate_pairwise_retry_route("
            f"{P}.PairwiseRetryDestination.Participant({group}, {peer}, "
            f"Option.Some({P}.AddressingMode.Lid)), {peer})? == true",
            f"assert {P}.validate_pairwise_retry_route("
            f"{P}.PairwiseRetryDestination.Participant({broadcast}, "
            f"{peer}, Option.None), {peer})? == true"]
        bad = [
            (f"{P}.PairwiseRetryDestination.Direct({group}, Option.None)",
             peer, "InvalidDirectDestination"),
            (f"{P}.PairwiseRetryDestination.Direct({peer}, "
             f"Option.Some({group}))", peer, "InvalidDirectRecipient"),
            (f"{P}.PairwiseRetryDestination.Participant({group}, {peer}, "
             "Option.None)", peer, "MissingAddressingMode"),
            (f"{P}.PairwiseRetryDestination.Participant({broadcast}, "
             f"{peer}, Option.Some({P}.AddressingMode.Pn))", peer,
             "UnexpectedAddressingMode"),
            (f"{P}.PairwiseRetryDestination.Participant({status}, {peer}, "
             "Option.None)", peer, "InvalidParticipantDestination"),
            (f"{P}.PairwiseRetryDestination.Participant({peer}, {peer}, "
             "Option.None)", peer, "InvalidParticipantDestination"),
            (f"{P}.PairwiseRetryDestination.Participant({group}, {group}, "
             f"Option.Some({P}.AddressingMode.Pn))", peer,
             "InvalidParticipant"),
            (f"{P}.PairwiseRetryDestination.Direct({peer}, Option.None)",
             group, "InvalidEncryptionTarget"),
        ]
        for i, (dest, enc, code) in enumerate(bad):
            lines += [
                f"let bad{i} = try {{ {P}.validate_pairwise_retry_route"
                f"({dest}, {enc})? }} catch {{ e => "
                f"{P}.PairwiseRetryError.code(e) == {q(code)} }}",
                f"assert bad{i}"]
        return lines
    if kind == "pairwise_request":
        peer = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 2, 0)'
        dest = (f"{P}.PairwiseRetryDestination.Direct({peer}, "
                "Option.None)")
        return [
            f"assert {P}.validate_pairwise_retry_request({dest}, {peer}, "
            "\"MSG1\", 0)? == true",
            f"assert {P}.validate_pairwise_retry_request({dest}, {peer}, "
            "\"MSG1\", 4)? == true",
            f"let no_id = try {{ {P}.validate_pairwise_retry_request"
            f"({dest}, {peer}, \"\", 9)? }} catch {{ e => "
            f"{P}.PairwiseRetryError.code(e) == \"MissingMessageId\" }}",
            "assert no_id",
            f"let capped = try {{ {P}.validate_pairwise_retry_request"
            f"({dest}, {peer}, \"MSG1\", 5)? }} catch {{ e => "
            f"{P}.PairwiseRetryError.code(e) == \"InvalidRetryCount\" }}",
            "assert capped"]
    if kind == "retry_count":
        c = send["retry_counts"][case]
        raw = opt_str(c["input"])
        variant, admitted = c["retry"]
        lines = [f"let parsed = {P}.parse_retry_count({raw})",
                 f"assert {P}.RetryCount.code(parsed) == {q(variant)}"]
        if admitted is None:
            lines.append(f"assert {P}.RetryCount.admitted(parsed)"
                         ".is_none()")
        else:
            lines.append(f"assert {P}.RetryCount.admitted(parsed)"
                         f" == Option.Some({admitted})")
        lines += [f"assert {P}.parse_sender_retry_count({raw})"
                  f" == {c['sender']}",
                  f"assert {P}.SenderRetryCountBucket.label("
                  f"{P}.classify_sender_retry_count({raw}))"
                  f" == {q(bucket_label(c['bucket']))}"]
        return lines
    if kind == "retry_reason":
        c = send["retry_reasons"][case]
        return [f"assert {P}.RetryReason.code({P}.RetryReason."
                f"{c['variant']}) == {c['code']}",
                f"assert {P}.RetryReason.label({P}.RetryReason."
                f"{c['variant']}) == {q(c['label'])}",
                f"assert {P}.RetryReason.parse_code({c['code']})"
                f" == Option.Some({P}.RetryReason.{c['variant']})"]
    if kind == "retry_reason_unknown":
        return [f"assert {P}.RetryReason.parse_code(14).is_none()",
                f"assert {P}.RetryReason.parse_code(255).is_none()"]
    if kind == "session_recreation":
        lines = []
        cases = [(0, False, None, 100, "Missing"),
                 (9, False, 100, 100, "Missing"),
                 (0, True, None, 100, None),
                 (1, True, None, 100, None),
                 (2, True, None, 100, "Expired"),
                 (2, True, 100, 100 + 3599, None),
                 (2, True, 100, 100 + 3600, "Expired"),
                 (2, True, 200, 100, None),
                 (5, True, 0, 3600, "Expired")]
        for i, (count, has, last, now, expect) in enumerate(cases):
            last_lit = "Option.None" if last is None else \
                f"Option.Some({last})"
            lines.append(
                f"let outcome{i} = {P}.session_recreation({count}, "
                f"{b(has)}, {last_lit}, {now})")
            if expect is None:
                lines.append(f"assert outcome{i}.is_none()")
            else:
                lines.append(f"assert outcome{i} == Option.Some("
                             f"{P}.SessionRecreation.{expect})")
        lines += [f"assert {P}.SessionRecreation.reason("
                  f"{P}.SessionRecreation.Missing) == \"we don't have a "
                  "Signal session with them\"",
                  f"assert {P}.SessionRecreation.reason("
                  f"{P}.SessionRecreation.Expired) == \"retry count > 1 "
                  "and over an hour since last recreation\""]
        return lines
    if kind == "registration":
        return [f"assert {P}.registration_mismatch(0, 42) == false",
                f"assert {P}.registration_mismatch(42, 42) == false",
                f"assert {P}.registration_mismatch(42, 43)",
                f"assert {P}.parse_registration_id([0, 0, 1, 2])"
                " == Option.Some(258)",
                f"assert {P}.parse_registration_id([1])"
                " == Option.Some(1)",
                f"assert {P}.parse_registration_id([1, 2])"
                " == Option.Some(258)",
                f"assert {P}.parse_registration_id([1, 2, 3])"
                " == Option.Some(66051)",
                f"assert {P}.parse_registration_id([]).is_none()",
                f"assert {P}.parse_registration_id([1, 2, 3, 4, 5])"
                ".is_none()"]
    if kind == "base_key_action":
        return [f"assert {P}.base_key_action(0) == {P}.BaseKeyAction.Keep",
                f"assert {P}.base_key_action(1) == {P}.BaseKeyAction.Keep",
                f"assert {P}.base_key_action(2) == {P}.BaseKeyAction.Save",
                f"assert {P}.base_key_action(3) == {P}.BaseKeyAction.Check",
                f"assert {P}.base_key_action(255)"
                f" == {P}.BaseKeyAction.Check",
                f"assert {P}.BaseKeyAction.code({P}.BaseKeyAction.Save)"
                " == \"Save\""]
    if kind == "include_keys":
        return [f"assert {P}.should_include_keys(1, "
                f"{P}.RetryReason.BadMac) == false",
                f"assert {P}.should_include_keys(2, "
                f"{P}.RetryReason.UnknownError)",
                f"assert {P}.should_include_keys_with_policy(0, true, "
                "false)",
                f"assert {P}.should_include_keys_with_policy(0, false, "
                "true)",
                f"assert {P}.should_include_keys_with_policy(1, false, "
                "false) == false",
                f"assert {P}.should_drop_unknown_device_retry(true, "
                "false)",
                f"assert {P}.should_drop_unknown_device_retry(true, "
                "true) == false",
                f"assert {P}.should_drop_unknown_device_retry(false, "
                "false)"]
    if kind == "receipt_meta_mode":
        return [f"assert {P}.receipt_meta_mode(0).is_none()",
                f"assert {P}.receipt_meta_mode(4) == Option.Some(4)",
                f"assert {P}.receipt_meta_mode(7) == Option.Some(7)"]
    if kind == "audience_envelope":
        device_a = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 2, 0)'
        device_b = f'{P}.make_jid("100000000000001", {P}.Server.Lid, 0, 3, 0)'
        new_device = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 9, 0)'
        return [
            f"let wrapped = {P}.wrap_group_audience([9, 8, 7], "
            f"[{device_a}, {device_b}, {device_a}])",
            "assert wrapped.is_some()",
            "let bytes: Vec<u8> = match wrapped { Option.Some(v) => v, "
            "Option.None => [] }",
            "assert bytes[0] == 0",
            "assert bytes[1] == 6",
            "assert bytes[5] == 2",
            f"let stripped = {P}.strip_group_audience(bytes)",
            "assert stripped.is_some()",
            "let payload: Vec<u8> = match stripped { Option.Some(v) => v, "
            "Option.None => [] }",
            "assert payload.len() == 3",
            "assert payload[0] == 9",
            f"let hit = {P}.group_audience_hit(bytes, [{device_b}])",
            "assert hit.is_some()",
            "let hit_pair: (bool, Vec<u8>) = match hit { Option.Some(v) => v, "
            "Option.None => (false, []) }",
            "assert hit_pair.0",
            "assert hit_pair.1.len() == 3",
            f"let miss = {P}.group_audience_hit(bytes, [{new_device}])",
            "let miss_pair: (bool, Vec<u8>) = match miss { Option.Some(v) => v, "
            "Option.None => (true, []) }",
            "assert miss_pair.0 == false"]
    if kind == "audience_envelope_bad":
        device_a = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 2, 0)'
        return [
            f"assert {P}.strip_group_audience([9, 8, 7]).is_none()",
            f"let wrapped = {P}.wrap_group_audience([9], [{device_a}])",
            "let bytes: Vec<u8> = match wrapped { Option.Some(v) => v, "
            "Option.None => [] }",
            "let truncated = bytes.slice(0, 4)",
            f"assert {P}.strip_group_audience(truncated).is_none()",
            f"assert {P}.group_audience_hit(truncated, [{device_a}])"
            ".is_none()",
            f"assert {P}.strip_group_audience([0, 6, 0, 0, 0, 9, 1])"
            ".is_none()"]
    if kind == "group_retry_authorized":
        listed = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 2, 0)'
        listed_user = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 0, 0)'
        unlisted = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 9, 0)'
        companion = f'{P}.make_jid("10003", {P}.Server.Pn, 0, 2, 0)'
        hosted = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 99, 0)'
        own_user = f'{P}.make_jid("10003", {P}.Server.Pn, 0, 0, 0)'
        other = f'{P}.make_jid("10009", {P}.Server.Pn, 0, 0, 0)'
        auth = f"{P}.group_retry_authorized"
        return [
            f"assert {auth}([{companion}], Option.Some({OWN}), "
            "Option.None, Option.None, false, false)",
            f"assert {auth}([{listed}], Option.Some({OWN}), Option.None, "
            f"Option.Some([{listed_user}]), true, true)",
            f"assert {auth}([{listed}], Option.Some({OWN}), Option.None, "
            f"Option.Some([{listed_user}]), true, false) == false",
            f"assert {auth}([{listed}], Option.Some({OWN}), Option.None, "
            f"Option.Some([{listed_user}]), false, true) == false",
            f"assert {auth}([{listed}], Option.Some({OWN}), Option.None, "
            "Option.None, true, true) == false",
            f"assert {auth}([{unlisted}], Option.Some({OWN}), Option.None, "
            f"Option.Some([{listed_user}]), false, true) == false",
            f"assert {auth}([{listed}], Option.Some({OWN}), Option.None, "
            f"Option.Some([{other}]), true, true) == false",
            f"assert {auth}([{OWN}], Option.Some({OWN}), Option.None, "
            f"Option.Some([{own_user}]), true, true) == false",
            f"assert {auth}([{hosted}], Option.Some({OWN}), Option.None, "
            f"Option.Some([{listed_user}]), true, true) == false",
            f"assert {auth}([], Option.Some({OWN}), Option.None, "
            f"Option.Some([{listed_user}]), true, true) == false",
            f"assert {P}.same_history_address({listed}, {listed_user})",
            f"assert {P}.own_device_verified([{companion}], "
            f"Option.Some({OWN}), Option.None)"]
    if kind == "receipt_visibility":
        dm = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 0, 0)'
        group = f'{P}.make_jid("120363000000000001", {P}.Server.Group, 0, 0, 0)'
        newsletter = f'{P}.make_jid("120363000000000002", {P}.Server.Newsletter, 0, 0, 0)'
        status = f'{P}.make_jid("status", {P}.Server.Broadcast, 0, 0, 0)'
        vis = f"{P}.ReceiptVisibility"
        return [
            f"assert {P}.ReceiptVisibility.code("
            f"{P}.receipt_visibility_default()) == \"AccountPrivacy\"",
            f"assert {vis}.self_only({vis}.AccountPrivacy, {dm}, true)",
            f"assert {vis}.self_only({vis}.AccountPrivacy, {dm}, false)"
            " == false",
            f"assert {vis}.self_only({vis}.AccountPrivacy, {group}, true)"
            " == false",
            f"assert {vis}.self_only({vis}.AccountPrivacy, {status}, true)",
            f"assert {vis}.self_only({vis}.Visible, {dm}, true) == false",
            f"assert {vis}.self_only({vis}.SelfOnly, {group}, false)",
            f"assert {vis}.self_only({vis}.Visible, {newsletter}, false)",
            f"assert {P}.receipt_eq({P}.receipt_read_type("
            f"{vis}.AccountPrivacy, {dm}, true), "
            f"{P}.ReceiptType.ReadSelf)",
            f"assert {P}.receipt_eq({P}.receipt_read_type("
            f"{vis}.AccountPrivacy, {group}, true), "
            f"{P}.ReceiptType.Read)",
            f"assert {P}.receipt_eq({P}.receipt_played_type("
            f"{vis}.Visible, {newsletter}, false), "
            f"{P}.ReceiptType.PlayedSelf)",
            f"assert {P}.receipt_eq({P}.receipt_played_type("
            f"{vis}.Visible, {dm}, true), {P}.ReceiptType.Played)"]
    if kind == "receipt_chunks":
        return [f"assert {P}.receipt_chunk_sizes(0).len() == 0",
                f"let one = {P}.receipt_chunk_sizes(1)",
                "assert one.len() == 1",
                "assert one[0] == 1",
                f"let full = {P}.receipt_chunk_sizes(256)",
                "assert full.len() == 1",
                "assert full[0] == 256",
                f"let over = {P}.receipt_chunk_sizes(257)",
                "assert over.len() == 2",
                "assert over[0] == 256",
                "assert over[1] == 1",
                f"let many = {P}.receipt_chunk_sizes(600)",
                "assert many.len() == 3",
                "assert many[2] == 88"]
    if kind == "receipt_addressing":
        return receipt_addressing_lines()
    if kind == "delivery_receipt":
        return delivery_receipt_lines()
    if kind == "nack_reason":
        c = send["nacks"][case]
        return [f"assert {P}.NackReason.code({P}.NackReason."
                f"{c['variant']}) == {c['code']}",
                f"assert {P}.nack_eq({P}.NackReason.parse_code"
                f"({c['code']}), {P}.NackReason.{c['variant']})"]
    if kind == "nack_unknown":
        return [f"assert {P}.NackReason.code({P}.NackReason.parse_code"
                "(599)) == 599",
                f"assert {P}.nack_eq({P}.NackReason.parse_code(421), "
                f"{P}.NackReason.StaleGroupAddressingMode)",
                f"assert {P}.nack_eq({P}.NackReason.parse_code(420), "
                f"{P}.NackReason.StaleGroupAddressingMode) == false"]
    if kind == "nack_gates":
        return [
            f"assert {P}.nack_class_allowed({P}.NackReason.ParsingError, "
            "\"message\")",
            f"assert {P}.nack_class_allowed({P}.NackReason.ParsingError, "
            "\"receipt\")",
            f"assert {P}.nack_class_allowed({P}.NackReason.ParsingError, "
            "\"iq\") == false",
            f"assert {P}.nack_class_allowed("
            f"{P}.NackReason.UnrecognizedStanza, \"iq\")",
            f"assert {P}.nack_failure_reason_meta("
            f"{P}.NackReason.InvalidProtobuf, Option.Some(7))"
            " == Option.Some(7)",
            f"assert {P}.nack_failure_reason_meta("
            f"{P}.NackReason.InvalidProtobuf, Option.None).is_none()",
            f"assert {P}.nack_failure_reason_meta("
            f"{P}.NackReason.ParsingError, Option.Some(7)).is_none()"]
    if kind == "ack_decision":
        c = send["ack_cases"][case]
        d = c["decision"]
        return [
            f"let decision = {P}.ack_decision({P}.AckInput {{ "
            f"code: {opt_str(c['code'])}, error: {opt_str(c['error'])}, "
            f"phash: {opt_str(c['phash'])}, "
            f"expected_phash: {q(c['expected'])}, "
            f"group: {b(c['group'])}, scheduled: {b(c['scheduled'])}, "
            f"scheduled_dm: {b(c['scheduled_dm'])}, "
            f"generation_matches: {b(c['generation_matches'])}, "
            f"has_id: {b(c['has_id'])}, "
            f"dm_devices: {b(c['dm_devices'])} }})",
            f"assert {P}.AckVerdict.code(decision.verdict)"
            f" == {q(d['verdict'])}",
            f"assert decision.confirm_skdm == {b(d['confirm_skdm'])}",
            f"assert decision.pend_cleanup == {b(d['pend_cleanup'])}",
            f"assert decision.rollback_waiting"
            f" == {b(d['rollback_waiting'])}"]
    if kind == "settlement_effect":
        return [
            f"let cell = {P}.memory_settlement()",
            f"provide {{ {P}.SendSettlement.Memory(cell.share()) }} {{",
            f"    {P}.apply_ack_settlement({P}.AckDecision {{ verdict: "
            f"{P}.AckVerdict.BindAudience, confirm_skdm: true, "
            "pend_cleanup: false, rollback_waiting: false }, "
            "\"120363000000000001@g.us\", \"MSG1\")",
            f"    {P}.apply_ack_settlement({P}.AckDecision {{ verdict: "
            f"{P}.AckVerdict.RollbackGroup, confirm_skdm: false, "
            "pend_cleanup: false, rollback_waiting: false }, "
            "\"120363000000000001@g.us\", \"MSG2\")",
            f"    {P}.apply_ack_settlement({P}.AckDecision {{ verdict: "
            f"{P}.AckVerdict.Nothing, confirm_skdm: false, "
            "pend_cleanup: false, rollback_waiting: false }, "
            "\"120363000000000001@g.us\", \"MSG3\")",
            "}",
            f"let actions = {P}.settlement_actions(cell)",
            "assert actions.len() == 3",
            "assert actions[0] == \"confirm:120363000000000001@g.us\"",
            "assert actions[1] == \"bind:120363000000000001@g.us:MSG1\"",
            "assert actions[2] == \"rollback:120363000000000001@g.us:MSG2\"",
            "std.sync.Shared.release_mutex(move cell)"]
    if kind == "invariant.phash_order":
        devices = send["hashes"][3]["devices"]
        reversed_devices = list(reversed(devices))
        return [f"assert {P}.participant_list_hash"
                f"({jid_list(devices)})? == {P}.participant_list_hash"
                f"({jid_list(reversed_devices)})?"]
    if kind == "invariant.retry_cap":
        lines = []
        for raw in ["5", "15", "51", "500", "99999999999999999999"]:
            lines.append(f"assert {P}.RetryCount.code("
                         f"{P}.parse_retry_count(Option.Some({q(raw)})))"
                         " == \"Refused\"")
            lines.append(f"assert {P}.parse_sender_retry_count(Option.Some({q(raw)}))"
                         " == 5")
        return lines
    raise ValueError(f"unknown send check kind {kind}")


def bucket_label(bucket):
    return {"Absent": "absent", "Malformed": "malformed", "Zero": "0",
            "One": "1", "Two": "2", "Three": "3", "Four": "4",
            "AtOrAboveCap": "ge5"}[bucket]


def receipt_addressing_lines():
    own = OWN
    peer = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 2, 0)'
    peer_user = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 0, 0)'
    group = f'{P}.make_jid("120363000000000001", {P}.Server.Group, 0, 0, 0)'
    status = f'{P}.make_jid("status", {P}.Server.Broadcast, 0, 0, 0)'
    addr = f"{P}.address_receipt"
    return [
        f"assert {P}.is_peer_thread({peer})",
        f"assert {P}.is_peer_thread({group}) == false",
        f"assert {P}.is_peer_thread({status}) == false",
        f"assert {P}.is_receipt_user({peer})",
        f"assert {P}.is_receipt_user({group}) == false",
        f"let alt = {P}.receipt_sender_alt("
        f"{P}.make_jid(\"100000000000001\", {P}.Server.Lid, 0, 2, 0), "
        f"Option.Some({peer_user}))",
        "assert alt.is_some()",
        f"assert {P}.receipt_sender_alt({peer}, Option.Some({peer_user}))"
        ".is_none()",
        f"let dm = {addr}({own}, Option.Some({peer}), "
        f"{P}.ReceiptType.Read, false, true)",
        f"assert {P}.Jid.render(dm.chat) == \"10001@s.whatsapp.net\"",
        "assert dm.is_from_me",
        f"assert {P}.receipt_eq(dm.receipt_type, "
        f"{P}.ReceiptType.ReadSelf)",
        f"let grp = {addr}({group}, Option.Some({peer}), "
        f"{P}.ReceiptType.Played, true, true)",
        f"assert {P}.Jid.render(grp.chat)"
        " == \"120363000000000001@g.us\"",
        "assert grp.recipient.is_none()",
        f"assert {P}.receipt_eq(grp.receipt_type, "
        f"{P}.ReceiptType.PlayedSelf)",
        f"let retry = {addr}({own}, Option.Some({peer}), "
        f"{P}.ReceiptType.Retry, false, true)",
        "assert retry.is_from_me == false",
        f"assert {P}.Jid.render(retry.chat)"
        " == \"10003:1@s.whatsapp.net\"",
        f"let peer_read = {addr}({peer}, Option.None, "
        f"{P}.ReceiptType.Read, false, false)",
        "assert peer_read.is_from_me == false",
        f"assert {P}.receipt_eq(peer_read.receipt_type, "
        f"{P}.ReceiptType.Read)",
        f"let no_peer = {addr}({own}, Option.None, "
        f"{P}.ReceiptType.ReadSelf, false, true)",
        "assert no_peer.is_from_me == false",
        f"let status_read = {addr}({status}, Option.Some({peer}), "
        f"{P}.ReceiptType.Read, false, true)",
        f"assert {P}.Jid.render(status_read.chat)"
        " == \"status@broadcast\"",
        "assert status_read.is_from_me",
        f"assert {P}.receipt_eq(status_read.receipt_type, "
        f"{P}.ReceiptType.ReadSelf)",
        "assert status_read.recipient.is_some()"]


def delivery_receipt_lines():
    chat = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 0, 0)'
    sender = f'{P}.make_jid("10001", {P}.Server.Pn, 0, 2, 0)'
    group = f'{P}.make_jid("120363000000000001", {P}.Server.Group, 0, 0, 0)'
    model = f"{P}.delivery_receipt_model"
    return [
        f"assert fx_opt_str({P}.delivery_receipt_type("
        f"{P}.MessageCategory.Peer, true, false, true))"
        " == \"peer_msg\"",
        f"assert fx_opt_str({P}.delivery_receipt_type("
        f"{P}.MessageCategory.Empty, true, false, false))"
        " == \"sender\"",
        f"assert fx_opt_str({P}.delivery_receipt_type("
        f"{P}.MessageCategory.Empty, false, false, false))"
        " == \"inactive\"",
        f"assert fx_opt_str({P}.delivery_receipt_type("
        f"{P}.MessageCategory.Empty, false, false, true))"
        " == \"<none>\"",
        f"assert fx_opt_str({P}.delivery_receipt_type("
        f"{P}.MessageCategory.Empty, false, true, false))"
        " == \"<none>\"",
        f"let dm = {model}({chat}, {sender}, Option.None, "
        f"{P}.MessageCategory.Empty, false, false, false, true, \"M1\")",
        f"assert {P}.Jid.render(dm.to) == \"10001:2@s.whatsapp.net\"",
        "assert dm.receipt_type.is_none()",
        "assert dm.participant.is_none()",
        "assert dm.id == \"M1\"",
        f"let grp = {model}({group}, {sender}, Option.None, "
        f"{P}.MessageCategory.Empty, true, false, false, false, \"M2\")",
        f"assert {P}.Jid.render(grp.to)"
        " == \"120363000000000001@g.us\"",
        "assert fx_opt_str(grp.receipt_type) == \"inactive\"",
        "assert grp.participant.is_some()",
        f"let self_fanout = {model}({chat}, {sender}, "
        f"Option.Some({chat}), {P}.MessageCategory.Empty, false, true, "
        "false, true, \"M3\")",
        "assert fx_opt_str(self_fanout.receipt_type) == \"sender\"",
        "assert self_fanout.recipient.is_some()",
        f"let peer = {model}({chat}, {sender}, Option.Some({chat}), "
        f"{P}.MessageCategory.Peer, false, true, false, true, \"M4\")",
        "assert fx_opt_str(peer.receipt_type) == \"peer_msg\"",
        "assert peer.recipient.is_none()"]
