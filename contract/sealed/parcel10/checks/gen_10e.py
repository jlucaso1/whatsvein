#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10e checks.

Imported by run_checks.py; kinds are prefixed `10e.`. Fixture data is
fixtures/encrypt_stanza_ab_payload.json. fx_fill32/fx_to_hex/
fx_opt_str/fx_vec_hex/fx_opt_vec_hex/fx_device come from the
run_checks prelude in the same generated harness.
"""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\n", "\\n").replace("\t", "\\t"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def jid(s: str) -> str:
    return f"{P}.parse_jid({q(s)})?"


def outcome(expr: str, err_type: str) -> str:
    return (f'try {{ let _v = {expr}?; "ok" }} '
            f'catch {{ e => {P}.{err_type}.code(e) }}')


STR_SLOTS = {"protocol_type", "secret_enc_type", "matched_text",
             "reaction_text", "peer_request_type", "member_label",
             "protocol_key_id"}
BOOL_SLOTS = {"member_label_set", "protocol_edited_message",
              "keep_undo", "poll_update_vote"}
OPT_BOOL_SLOTS = {"protocol_key_from_me", "keep_key_from_me",
                  "video_gif_playback", "audio_ptt", "location_is_live",
                  "image_view_once", "video_view_once",
                  "audio_view_once", "ptv_view_once"}


class ProtoBuilder:
    def __init__(self):
        self.lines = []
        self.count = 0

    def build(self, desc) -> str:
        var = f"m{self.count}"
        self.count += 1
        self.lines.append(f"let {var} = {P}.proto_empty()")
        for field in desc.get("fields", []):
            self.lines.append(f"{var}.fields.push({q(field)})")
        for key, value in desc.items():
            if key in ("fields", "wrappers"):
                continue
            if key in STR_SLOTS:
                self.lines.append(
                    f"{var}.{key} = Option.Some({q(value)})")
            elif key in BOOL_SLOTS:
                self.lines.append(f"{var}.{key} = {b(value)}")
            elif key in OPT_BOOL_SLOTS:
                self.lines.append(
                    f"{var}.{key} = Option.Some({b(value)})")
            else:
                raise ValueError(f"unknown proto slot {key}")
        for field, inner in desc.get("wrappers", []):
            if inner is None:
                self.lines.append(
                    f"{var}.wrappers.push({P}.ProtoWrapper "
                    f"{{ field: {q(field)}, inner: Option.None }})")
            else:
                inner_var = self.build(inner)
                self.lines.append(
                    f"{var}.wrappers.push({P}.ProtoWrapper "
                    f"{{ field: {q(field)}, "
                    f"inner: Option.Some({inner_var}) }})")
        return var


def proto_lines(desc, fn_assert):
    builder = ProtoBuilder()
    var = builder.build(desc)
    return builder.lines + fn_assert(var)


def gen_10e(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10e.wrapper_tables":
        lines = [f"assert {P}.classified_wrapper_fields().len() == 25",
                 f"assert {P}.history_wrapper_fields().len() == 31"]
        for i, name in enumerate(fx["classified_wrappers"]):
            lines.append(
                f"assert {P}.classified_wrapper_fields()[{i}] == {q(name)}")
        for i, name in enumerate(fx["history_wrappers"]):
            lines.append(
                f"assert {P}.history_wrapper_fields()[{i}] == {q(name)}")
        return lines
    if kind == "10e.history_wrapper":
        name = fx["history_wrappers"][case]
        bundle = {"fields": ["message_history_bundle"], "wrappers": []}
        single = {"fields": [], "wrappers": [[name, bundle]]}
        double = {"fields": [], "wrappers": [[name, single]]}
        empty = {"fields": [], "wrappers": [[name, None]]}
        lines = []
        for desc, expect in ((single, True), (double, True),
                             (empty, False)):
            lines += proto_lines(desc, lambda v, e=expect: [
                f"assert {P}.contains_group_history_payload({v}) == {b(e)}"])
        return lines
    if kind == "10e.history_direct":
        lines = []
        for fields, expect in (
                (["message_history_bundle"], True),
                (["message_history_notice"], True),
                (["conversation"], False), ([], False)):
            lines += proto_lines(
                {"fields": fields, "wrappers": []},
                lambda v, e=expect: [
                    f"assert {P}.contains_group_history_payload({v})"
                    f" == {b(e)}"])
        return lines
    if kind == "10e.unwrap_wrapper":
        name = fx["classified_wrappers"][case]
        desc = {"fields": [], "wrappers": [[name, {
            "fields": ["conversation"], "wrappers": []}]]}
        return proto_lines(desc, lambda v: [
            f"assert {P}.proto_has_field({P}.unwrap_message({v}), "
            f"\"conversation\")"])
    if kind == "10e.unwrap_rules":
        lines = []
        # Edited never unwraps.
        lines += proto_lines(
            {"fields": [], "wrappers": [["edited_message", {
                "fields": ["image_message"], "wrappers": []}]]},
            lambda v: [
                f"assert {P}.proto_has_field({P}.unwrap_message({v}), "
                f"\"edited_message\")",
                f"assert {P}.proto_has_field({P}.unwrap_message({v}), "
                f"\"image_message\") == false"])
        # Empty wrapper stops the walk.
        lines += proto_lines(
            {"fields": [], "wrappers": [["ephemeral_message", None]]},
            lambda v: [
                f"assert {P}.proto_has_field({P}.unwrap_message({v}), "
                f"\"ephemeral_message\")"])
        # Table order wins over insertion order: ephemeral before
        # view-once even when view-once was inserted first.
        lines += proto_lines(
            {"fields": [], "wrappers": [
                ["view_once_message",
                 {"fields": ["conversation"], "wrappers": []}],
                ["ephemeral_message",
                 {"fields": ["image_message"], "wrappers": []}]]},
            lambda v: [
                f"assert {P}.proto_has_field({P}.unwrap_message({v}), "
                f"\"image_message\")"])
        # Device-sent descends after classified wrappers, repeatedly.
        lines += proto_lines(
            {"fields": [], "wrappers": [["device_sent_message", {
                "fields": [], "wrappers": [["ephemeral_message", {
                    "fields": ["reaction_message"], "wrappers": []}]]}]]},
            lambda v: [
                f"assert {P}.proto_has_field({P}.unwrap_message({v}), "
                f"\"reaction_message\")"])
        return lines
    if kind == "10e.stanza_type":
        c = fx["stanza_cases"][case]
        return proto_lines(c["msg"], lambda v: [
            f"assert {P}.stanza_type_from_message({v}) == {q(c['expect'])}"])
    if kind == "10e.media_type":
        c = fx["media_cases"][case]
        return proto_lines(c["msg"], lambda v: [
            f"assert fx_opt_str({P}.media_type_from_message({v})) == "
            f"{q(c['expect'] if c['expect'] is not None else '<none>')}"])
    if kind == "10e.meta":
        c = fx["meta_cases"][case]
        if c["expect"] is None:
            return proto_lines(c["msg"], lambda v: [
                f"assert {P}.message_meta_from_message({v}).is_none()"])
        return proto_lines(c["msg"], lambda v: [
            f"let meta = match {P}.message_meta_from_message({v}) "
            f"{{ Option.Some(n) => n, Option.None => "
            f"{P}.stanza_empty_node(\"none\", []) }}",
            f"assert {P}.stanza_render(meta) == {q(c['expect'])}"])
    if kind == "10e.meta_recursion":
        return [
            f"let deep = {P}.proto_with_fields([\"image_message\"])",
            "deep.image_view_once = Option.Some(true)",
            "for _i in 0..99 {",
            f"    deep = {P}.proto_wrap(\"ephemeral_message\", deep)",
            "}",
            f"assert {P}.message_meta_from_message(deep).is_some()",
            f"let too_deep = {P}.proto_wrap(\"ephemeral_message\", deep)",
            f"assert {P}.message_meta_from_message(too_deep).is_none()",
        ]
    if kind == "10e.hide":
        c = fx["hide_cases"][case]
        return proto_lines(c["msg"], lambda v: [
            f"assert {P}.should_hide_decrypt_fail({v}) == {b(c['expect'])}"])
    if kind == "10e.hide_edit":
        lines = []
        for wire, expect in ((None, False), ("", False), ("1", True),
                             ("2", True), ("3", True), ("7", False),
                             ("8", False), ("99", True)):
            edit = ("Option.None" if wire is None else
                    f"Option.Some({P}.edit_attribute_parse({q(wire)}))")
            lines.append(
                f"assert {P}.should_hide_decrypt_fail_for_send({edit}, "
                f"{P}.proto_with_fields([\"conversation\"])) == {b(expect)}")
        lines.append(
            f"assert {P}.should_hide_decrypt_fail_for_send(Option.None, "
            f"{P}.proto_with_fields([\"reaction_message\"]))")
        return lines
    if kind == "10e.peer_options":
        request, priority, privacy = fx["peer_options"][case]
        desc = {"fields": ["protocol_message"], "wrappers": []}
        if request is not None:
            desc["peer_request_type"] = request
        return proto_lines(desc, lambda v: [
            f"let opts = {P}.peer_message_options_from_message({v})",
            f"assert {P}.PushPriority.wire(opts.push_priority) == "
            f"{q(priority)}",
            f"assert fx_opt_str(match opts.privacy_sensitive "
            f"{{ Option.Some(p) => Option.Some("
            f"{P}.PrivacySensitiveType.wire(p)), "
            f"Option.None => Option.None }}) == "
            f"{q(privacy if privacy is not None else '<none>')}"])
    if kind == "10e.edit_wire":
        lines = []
        for wire in ["", "1", "2", "3", "7", "8", "99", "anything"]:
            lines.append(
                f"assert {P}.EditAttribute.wire("
                f"{P}.edit_attribute_parse({q(wire)})) == {q(wire)}")
        lines.append(
            f"assert {P}.PushPriority.wire({P}.PushPriority.High) == \"high\"")
        lines.append(
            f"assert {P}.PushPriority.wire({P}.PushPriority.HighForce) "
            f"== \"high_force\"")
        lines.append(
            f"assert {P}.PrivacySensitiveType.wire("
            f"{P}.PrivacySensitiveType.OnDemand) == \"1\"")
        lines.append(
            f"let d = {P}.peer_options_default()")
        lines.append(
            f"assert d.push_priority == {P}.PushPriority.High "
            f"&& d.privacy_sensitive.is_none()")
        return lines
    if kind == "10e.edit_infer":
        c = fx["edit_infer_cases"][case]
        return proto_lines(c["msg"], lambda v: [
            f"assert fx_opt_str(match {P}.edit_attribute_infer({v}) "
            f"{{ Option.Some(e) => Option.Some({P}.EditAttribute.wire(e)), "
            f"Option.None => Option.None }}) == "
            f"{q(c['expect'] if c['expect'] is not None else '<none>')}"])
    if kind == "10e.envelope":
        stanza, poll, mode, expect = fx["envelope"][case]
        stanza_expr = ("Option.None" if stanza is None else
                       f"Option.Some({P}.StanzaMessageType.parse({q(stanza)}))")
        poll_expr = ("Option.None" if poll is None else
                     f"Option.Some(match {P}.PollType.parse_known({q(poll)}) "
                     f"{{ Option.Some(p) => p, Option.None => "
                     f"{P}.PollType.Creation }})")
        return [f"assert {P}.envelope_is_coherent({stanza_expr}, "
                f"{poll_expr}, {P}.DecryptFailMode.parse_or_default("
                f"{q(mode)})) == {b(expect)}"]
    if kind == "10e.bot_welcome":
        lines = []
        direct = {"fields": ["protocol_message"], "wrappers": [],
                  "protocol_type": "RequestWelcomeMessage"}
        wrapped = {"fields": [], "wrappers": [["bot_invoke_message",
                                              direct]]}
        other = {"fields": ["protocol_message"], "wrappers": [],
                 "protocol_type": "Revoke"}
        for desc, expect in ((direct, True), (wrapped, True),
                             (other, False),
                             ({"fields": ["conversation"],
                               "wrappers": []}, False)):
            lines += proto_lines(desc, lambda v, e=expect: [
                f"assert {P}.is_bot_request_welcome_message({v}) == {b(e)}"])
        return lines
    if kind == "10e.status_meta":
        lines = []
        cases = [
            ({"fields": ["image_message"], "wrappers": []}, True, None),
            ({"fields": ["reaction_message"], "wrappers": []}, False,
             None),
            ({"fields": ["enc_reaction_message"], "wrappers": []},
             False, None),
            ({"fields": ["protocol_message"], "wrappers": [],
              "protocol_type": "Revoke", "protocol_key_id": "ABC"},
             False, "ABC"),
            ({"fields": ["protocol_message"], "wrappers": [],
              "protocol_type": "Revoke"}, False, None),
            ({"fields": [], "wrappers": [["ephemeral_message", {
                "fields": ["protocol_message"], "wrappers": [],
                "protocol_type": "Revoke",
                "protocol_key_id": "XYZ"}]]}, False, "XYZ"),
        ]
        for desc, carries, target in cases:
            lines += proto_lines(desc, lambda v, c=carries, t=target: [
                f"assert {P}.status_carries_privacy_meta({v}) == {b(c)}",
                f"assert fx_opt_str({P}.status_revoke_target_id({v})) == "
                f"{q(t if t is not None else '<none>')}"])
        return lines
    if kind == "10e.builders":
        return [
            f"let label = {P}.build_member_label_message(\"crew\", 1234)",
            f"assert label.protocol_type == "
            f"Option.Some(\"GroupMemberLabelChange\")",
            "assert label.member_label_set",
            "assert fx_opt_str(label.member_label) == \"crew\"",
            "assert label.member_label_timestamp == Option.Some(1234)",
            f"assert {P}.stanza_type_from_message(label) == \"text\"",
            f"assert {P}.should_hide_decrypt_fail(label)",
            f"let clear = {P}.build_clear_chat_theme_message(42)",
            f"assert clear.protocol_type == "
            f"Option.Some(\"ChatThemeSetting\")",
            "assert clear.chat_theme_clear == Option.Some(true)",
            "assert clear.chat_theme_color_scheme.is_none()",
            "assert clear.chat_theme_timestamp_ms == Option.Some(42)",
            f"assert {P}.stanza_type_from_message(clear) == \"media\"",
            f"assert fx_opt_str({P}.media_type_from_message(clear)) == "
            f"\"chat_theme\"",
            f"assert {P}.message_meta_from_message(clear).is_none()",
            f"assert {P}.should_hide_decrypt_fail(clear)",
            f"let theme = {P}.build_chat_theme_setting_message("
            f"Option.Some(\"Emerald\"), Option.None, 7)",
            "assert fx_opt_str(theme.chat_theme_color_scheme) == "
            "\"Emerald\"",
            "assert theme.chat_theme_clear.is_none()",
        ]
    if kind == "10e.node_render":
        return [
            f"let node = {P}.stanza_node(\"message\", "
            f"[{P}.StanzaAttr {{ key: \"to\", value: \"a&\\\"b\" }}, "
            f"{P}.StanzaAttr {{ key: \"id\", value: \"1\" }}], "
            f"[{P}.stanza_bytes_node(\"enc\", "
            f"[{P}.StanzaAttr {{ key: \"v\", value: \"2\" }}], [0, 255]), "
            f"{P}.stanza_empty_node(\"meta\", []), "
            f"{P}.stanza_node(\"participants\", [], [])])",
            f"assert {P}.stanza_render(node) == {q('<message to="a&amp;&quot;b" id="1"><enc v="2">00ff</enc><meta/><participants></participants></message>')}",
            f"{q(chr(60) + 'message to=' + chr(34) + 'a&amp;&quot;b' + chr(34) + ' id=' + chr(34) + '1' + chr(34) + '><enc v=' + chr(34) + '2' + chr(34) + '>00ff</enc><meta/></participants></message>'.replace('</participants>', '<participants></participants>'))}",
            f"assert fx_opt_str({P}.stanza_attr(node, \"id\")) == \"1\"",
            f"assert {P}.stanza_attr(node, \"missing\").is_none()",
            f"assert {P}.stanza_children(node).len() == 3",
        ]
    return gen_10e_rest(fx, check)


def renders(expr):
    return f"{P}.jid_renders({expr})"


def gen_10e_rest(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10e.encrypt_constants":
        return [
            f"assert {P}.UNREGISTERED_DEVICE_CODE == 406",
            f"assert {P}.ENCRYPT_FANOUT_CONCURRENCY == 16",
            f"assert {P}.INLINE_ENCRYPT_DEVICES == 5",
            f"assert {P}.PROTO_RECURSION_LIMIT == 100",
        ]
    if kind == "10e.encrypt_errors":
        return [
            f"let sig = {P}.SessionSetupError.Signal(\"boom\")",
            f"assert {P}.SessionSetupError.code(sig) == \"Signal\"",
            f"assert {P}.SessionSetupError.message(sig) == \"boom\"",
            f"assert {P}.session_setup_server_error(sig).is_none()",
            f"let res = {P}.SessionSetupError.Resolver(\"refused\", "
            f"Option.Some({P}.ServerErrorInfo {{ code: 406, "
            f"text: \"gone\", error_type: Option.None, "
            f"backoff: Option.None }}))",
            f"assert {P}.SessionSetupError.code(res) == \"Resolver\"",
            f"assert {P}.SessionSetupError.message(res) == \"refused\"",
            f"let server = match {P}.session_setup_server_error(res) "
            f"{{ Option.Some(s) => s, Option.None => "
            f"{P}.ServerErrorInfo {{ code: 0, text: \"\", "
            f"error_type: Option.None, backoff: Option.None }} }}",
            "assert server.code == 406 && server.text == \"gone\"",
            f"assert {P}.DeviceEncryptionError.message("
            f"{P}.DeviceEncryptionError.Encrypt(\"a@c.us.0\", \"bad\")) == "
            f"\"failed to encrypt for a@c.us.0: bad\"",
            f"assert {P}.DeviceEncryptionError.message("
            f"{P}.DeviceEncryptionError.SessionSetup(\"a@c.us.0\", "
            f"\"bad\")) == \"failed to process pre-key bundle for "
            f"a@c.us.0: bad\"",
            f"assert {P}.DeviceEncryptionError.message("
            f"{P}.DeviceEncryptionError.Resolver(\"no\", Option.None)) "
            f"== \"no\"",
            f"assert {P}.DeviceEncryptionError.message("
            f"{P}.DeviceEncryptionError.TaskCanceled) == "
            f"\"spawned task did not produce a result (panic or runtime "
            f"shutdown)\"",
            f"assert {P}.DeviceEncryptionError.message("
            f"{P}.DeviceEncryptionError.NoCiphertext) == "
            f"\"no recipient device produced a ciphertext\"",
            f"assert {P}.DeviceEncryptionError.code("
            f"{P}.DeviceEncryptionError.NoCiphertext) == \"NoCiphertext\"",
        ]
    if kind == "10e.identity_role":
        account = "Option.Some([1, 2, 3])"
        none = "Option.None"
        omit = (f"{P}.SenderIdentityRole.MobilePrimary("
                f"{P}.PrimaryDeviceIdentityPolicy.Omit)")
        attach = (f"{P}.SenderIdentityRole.MobilePrimary("
                  f"{P}.PrimaryDeviceIdentityPolicy.AttachWhenAvailable)")
        comp = f"{P}.SenderIdentityRole.Companion"
        unknown = f"{P}.SenderIdentityRole.Unknown"
        fn = f"{P}.needs_device_identity_for_role"
        return [
            f"assert {P}.primary_device_identity_policy_default() == "
            f"{P}.PrimaryDeviceIdentityPolicy.Omit",
            f"assert {P}.sender_identity_role_default() == {comp}",
            f"assert {outcome(f'{P}.sender_identity_role_validate({unknown})', 'DeviceIdentityError')} == \"UnknownRole\"",
            f"assert {outcome(f'{P}.sender_identity_role_validate({comp})', 'DeviceIdentityError')} == \"ok\"",
            f"assert {P}.sender_identity_role_requires_account({comp})",
            f"assert {P}.sender_identity_role_requires_account({omit}) == false",
            f"assert {P}.sender_identity_role_requires_account({unknown}) == false",
            f"assert fx_opt_vec_hex({fn}(false, {none}, {comp})?) == \"<none>\"",
            f"assert {outcome(f'{fn}(true, {none}, {comp})', 'DeviceIdentityError')} == \"MissingAccount\"",
            f"assert fx_opt_vec_hex({fn}(true, {account}, {comp})?) == \"010203\"",
            f"assert fx_opt_vec_hex({fn}(true, {account}, {omit})?) == \"<none>\"",
            f"assert fx_opt_vec_hex({fn}(true, {none}, {omit})?) == \"<none>\"",
            f"assert fx_opt_vec_hex({fn}(true, {account}, {attach})?) == \"010203\"",
            f"assert fx_opt_vec_hex({fn}(true, {none}, {attach})?) == \"<none>\"",
            f"assert fx_opt_vec_hex({fn}(false, {account}, {attach})?) == \"<none>\"",
            f"assert {outcome(f'{fn}(false, {account}, {unknown})', 'DeviceIdentityError')} == \"UnknownRole\"",
            f"assert {outcome(f'{fn}(true, {account}, {unknown})', 'DeviceIdentityError')} == \"UnknownRole\"",
            f"assert {outcome(f'{P}.needs_device_identity(true, {none})', 'DeviceIdentityError')} == \"MissingAccount\"",
            f"assert fx_opt_vec_hex({P}.needs_device_identity(false, {none})?) == \"<none>\"",
            f"assert {P}.DeviceIdentityError.message({P}.DeviceIdentityError.UnknownRole) == \"unknown sending identity role\"",
            f"assert {P}.DeviceIdentityError.message({P}.DeviceIdentityError.MissingAccount) == \"pkmsg requires <device-identity> but no ADV account is present\"",
        ]
    if kind == "10e.recorded_errors":
        e = f"{P}.DeviceEncryptionError"
        return [
            f"let rec = {P}.recorded_errors_new()",
            f"let rec = {P}.recorded_errors_record(rec, {e}.TaskCanceled, false)",
            f"let rec = {P}.recorded_errors_record(rec, {e}.NoCiphertext, true)",
            f"let rec = {P}.recorded_errors_record(rec, {e}.Encrypt(\"a\", \"b\"), true)",
            f"assert {P}.DeviceEncryptionError.code(match rec.first "
            f"{{ Option.Some(x) => x, Option.None => {e}.NoCiphertext }})"
            f" == \"TaskCanceled\"",
            "assert rec.first_is_primary == false",
            f"assert {P}.DeviceEncryptionError.code(match "
            f"{P}.recorded_errors_primary_source(rec) "
            f"{{ Option.Some(x) => x, Option.None => {e}.TaskCanceled }})"
            f" == \"NoCiphertext\"",
            f"let rec2 = {P}.recorded_errors_record("
            f"{P}.recorded_errors_new(), {e}.NoCiphertext, true)",
            "assert rec2.first_is_primary",
            f"assert {P}.DeviceEncryptionError.code(match "
            f"{P}.recorded_errors_primary_source(rec2) "
            f"{{ Option.Some(x) => x, Option.None => {e}.TaskCanceled }})"
            f" == \"NoCiphertext\"",
            f"let rec3 = {P}.recorded_errors_record_primary(rec2, "
            f"{e}.TaskCanceled)",
            f"assert {P}.DeviceEncryptionError.code(match "
            f"{P}.recorded_errors_primary_source(rec3) "
            f"{{ Option.Some(x) => x, Option.None => {e}.NoCiphertext }})"
            f" == \"TaskCanceled\"",
            f"let rec4 = {P}.recorded_errors_record_primary("
            f"{P}.recorded_errors_new(), {e}.TaskCanceled)",
            f"let rec4 = {P}.recorded_errors_record(rec4, "
            f"{e}.NoCiphertext, false)",
            f"assert {P}.DeviceEncryptionError.code(match rec4.first "
            f"{{ Option.Some(x) => x, Option.None => {e}.TaskCanceled }})"
            f" == \"NoCiphertext\"",
            f"assert {P}.DeviceEncryptionError.code(match "
            f"{P}.recorded_errors_primary_source(rec4) "
            f"{{ Option.Some(x) => x, Option.None => {e}.NoCiphertext }})"
            f" == \"TaskCanceled\"",
        ]
    if kind == "10e.encrypt_fold":
        d1, d2, d3 = (jid("15550000001@s.whatsapp.net"),
                       jid("15550000002:1@s.whatsapp.net"),
                       jid("15550000003@s.whatsapp.net"))
        one = (f"{P}.EncryptOneResult {{ enc_type: \"msg\", "
               f"is_prekey: false, pq_session: false, ciphertext: [1] }}")
        pk = (f"{P}.EncryptOneResult {{ enc_type: \"pkmsg\", "
              f"is_prekey: true, pq_session: true, ciphertext: [2] }}")
        return [
            f"let folded = {P}.encrypt_fold([{d1}, {d2}, {d3}], "
            f"[{P}.EncryptOutcome.Encrypted({one}), "
            f"{P}.EncryptOutcome.Failed({P}.DeviceEncryptionError.TaskCanceled), "
            f"{P}.EncryptOutcome.Failed({P}.DeviceEncryptionError.NoCiphertext)], "
            f"[{d2}], true, [{d3}])",
            "assert folded.0.devices.len() == 1",
            "assert folded.0.includes_prekey_message == false",
            "assert folded.0.had_unregistered_device",
            "assert folded.0.rejected_devices.len() == 1",
            "assert folded.0.unkeyed_at_encrypt == 1",
            f"assert {renders('folded.0.devices[0].device_jid')} == "
            f"\"15550000001@s.whatsapp.net\"",
            f"let folded2 = {P}.encrypt_fold([{d1}, {d2}], "
            f"[{P}.EncryptOutcome.Encrypted({pk}), "
            f"{P}.EncryptOutcome.Skipped], [], false, [])",
            "assert folded2.0.includes_prekey_message",
            "assert folded2.0.unkeyed_at_encrypt == 0",
            "assert folded2.0.devices[0].pq_session",
            "assert folded2.1.first.is_none()",
        ]
    if kind == "10e.participant_node":
        lines = []
        cases = [
            ("pkmsg", True, True, "image", True, [0x44, 1],
             '<to jid="100000000000001:3@lid"><enc v="2" type="pkmsg" '
             'mediatype="image" decrypt-fail="hide" '
             'session_type="pq">4401</enc></to>'),
            ("pkmsg", True, False, "image", True, [0x44, 1],
             '<to jid="100000000000001:3@lid"><enc v="2" type="pkmsg" '
             'mediatype="image" decrypt-fail="hide">4401</enc></to>'),
            ("msg", False, False, None, False, [0x33],
             '<to jid="100000000000001:3@lid"><enc v="2" '
             'type="msg">33</enc></to>'),
            ("msg", False, True, None, False, [],
             '<to jid="100000000000001:3@lid"><enc v="2" type="msg" '
             'session_type="pq"></enc></to>'),
        ]
        for enc_type, is_prekey, pq, media, hide, cipher, expect in cases:
            media_expr = ("Option.None" if media is None
                          else f"Option.Some({q(media)})")
            cipher_lit = "[" + ", ".join(str(x) for x in cipher) + "]"
            lines.append(
                f"assert {P}.stanza_render("
                f"{P}.encrypted_device_to_participant_node("
                f"{P}.EncryptedDevice {{ device_jid: "
                f"{jid('100000000000001:3@lid')}, enc_type: {q(enc_type)}, "
                f"is_prekey: {b(is_prekey)}, pq_session: {b(pq)}, "
                f"ciphertext: {cipher_lit} }}, {media_expr}, {b(hide)}))"
                f" == {q(expect)}")
        return lines
    if kind == "10e.fanout_summary":
        d1, d2, d3 = (jid("15550000001@s.whatsapp.net"),
                       jid("15550000002:1@s.whatsapp.net"),
                       jid("15550000003@s.whatsapp.net"))
        enc = (f"{P}.EncryptedDevice {{ device_jid: {d2}, "
               f"enc_type: \"msg\", is_prekey: false, pq_session: false, "
               f"ciphertext: [1] }}")
        raw = (f"{P}.EncryptForDevicesRaw {{ devices: [{enc}], "
               f"includes_prekey_message: true, "
               f"had_unregistered_device: true, rejected_devices: [{d3}], "
               f"unkeyed_at_encrypt: 2 }}")
        return [
            f"let summary = {P}.encrypt_fanout_summary([{d1}, {d2}, {d3}], "
            f"{raw}, Option.Some({P}.DeviceEncryptionError.TaskCanceled))",
            "assert summary.includes_prekey_message",
            "assert summary.had_unregistered_device",
            "assert summary.encrypted_devices == 1",
            "assert summary.skipped_primary",
            f"assert {P}.jid_list_renders(summary.dropped_devices) == "
            f"\"15550000001@s.whatsapp.net,15550000003@s.whatsapp.net\"",
            "assert summary.first_error.is_some()",
            f"let raw2 = {P}.EncryptForDevicesRaw {{ devices: [{enc}], "
            f"includes_prekey_message: false, "
            f"had_unregistered_device: false, rejected_devices: [], "
            f"unkeyed_at_encrypt: 0 }}",
            f"let complete = {P}.encrypt_fanout_summary([{d2}], raw2, "
            f"Option.None)",
            "assert complete.dropped_devices.len() == 0",
            "assert complete.skipped_primary == false",
            f"let dup = {P}.encrypt_fanout_summary([{d2}, {d2}], raw2, "
            f"Option.None)",
            "assert dup.dropped_devices.len() == 0",
            "assert dup.skipped_primary == false",
            f"assert {P}.encrypt_drops_to_report(0) == 0",
            f"assert {P}.encrypt_drops_to_report(3) == 3",
        ]
    if kind == "10e.fingerprint":
        c = fx["fingerprints"][case]
        devices = ", ".join(
            f"{P}.make_jid({q(u)}, {P}.Server.{s}, 0, {d}, 0)"
            for u, s, d in c["devices"])
        return [f"assert {P}.device_list_fingerprint([{devices}]) == "
                f"{c['expect']}"]
    if kind == "10e.session_plan_model":
        lid = jid("100000000000001:5@lid")
        lid2 = jid("100000000000002@lid")
        dev = jid("15550000001:5@s.whatsapp.net")
        return [
            f"let plan = {P}.session_plan_assume_ready(4)",
            "assert plan.device_count == 4",
            "assert plan.encryption_overrides.len() == 0",
            "assert plan.effective_addresses.len() == 0",
            "assert plan.device_fingerprint == 0",
            "assert plan.had_unregistered_device == false",
            f"assert {P}.encryption_override_at([], 0).is_none()",
            f"assert {P}.encryption_override_at([], 7).is_none()",
            f"let overrides = {P}.record_encryption_override([], 3, 2, {lid})",
            "assert overrides.len() == 3",
            "assert overrides[0].is_none() && overrides[1].is_none()",
            f"assert fx_jid_render(overrides[2]) == "
            f"\"100000000000001:5@lid\"",
            f"let overrides = {P}.record_encryption_override(overrides, "
            f"3, 0, {lid2})",
            "assert overrides.len() == 3",
            f"assert fx_jid_render(overrides[0]) == \"100000000000002@lid\"",
            f"assert fx_opt_str({P}.encrypt_address_at("
            f"[\"memo@c.us.0\"], overrides, [{dev}], 0)) == \"memo@c.us.0\"",
            f"assert fx_opt_str({P}.encrypt_address_at([], overrides, "
            f"[{dev}], 0)) == \"100000000000002@lid.0\"",
            f"assert fx_opt_str({P}.encrypt_address_at([], [], [{dev}], 0))"
            f" == \"15550000001:5@c.us.0\"",
            f"assert {P}.encrypt_address_at([], [], [{dev}], 1).is_none()",
            f"assert {P}.server_discriminant({P}.Server.Call) == 11",
            f"assert {P}.server_discriminant({P}.Server.Pn) == 0",
        ]
    if kind == "10e.addressing_modes":
        a, bb = jid("15550000001@s.whatsapp.net"), jid("100000000000001@lid")
        return [
            f"assert {P}.session_addressing_code("
            f"{P}.session_addressing_normalize("
            f"{P}.SessionSignalAddressing.Parallel([{a}]), 2)) == \"Lookup\"",
            f"assert {P}.session_addressing_code("
            f"{P}.session_addressing_normalize("
            f"{P}.SessionSignalAddressing.Parallel([{a}, {bb}]), 2))"
            f" == \"Parallel\"",
            f"assert {P}.session_addressing_code("
            f"{P}.session_addressing_normalize("
            f"{P}.SessionSignalAddressing.Frozen([({a}, {bb})]), 9))"
            f" == \"Frozen\"",
            f"assert fx_jid_render({P}.frozen_signal_for_pairs("
            f"[({a}, {bb})], {a})) == \"100000000000001@lid\"",
            f"assert {P}.frozen_signal_for_pairs([({a}, {bb})], {bb})"
            f".is_none()",
        ]
    return gen_10e_plan(fx, check)


def plan_asserts(var, effective, overrides, indices, fetch):
    lines = [f"assert {var}.plan.effective_addresses.len() == "
             f"{len(effective)}"]
    for i, addr in enumerate(effective):
        lines.append(
            f"assert {var}.plan.effective_addresses[{i}] == {q(addr)}")
    for i, override in enumerate(overrides):
        if override is None:
            lines.append(
                f"assert {P}.encryption_override_at("
                f"{var}.plan.encryption_overrides, {i}).is_none()")
        else:
            lines.append(
                f"assert fx_jid_render({P}.encryption_override_at("
                f"{var}.plan.encryption_overrides, {i})) == {q(override)}")
    lines.append(
        f"assert {var}.indices_needing_prekeys.len() == {len(indices)}")
    for i, idx in enumerate(indices):
        lines.append(
            f"assert {var}.indices_needing_prekeys[{i}] == {idx}")
    lines.append(
        f"assert {P}.jid_list_renders({var}.fetch_jids) == "
        f"{q(','.join(fetch))}")
    return lines


def gen_10e_plan(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10e.plan_lookup":
        devices = ", ".join(jid(s) for s in [
            "15550000001@s.whatsapp.net", "16660000002:2@s.whatsapp.net",
            "17770000003@s.whatsapp.net", "100000000000003:1@lid",
            "18880000004@s.whatsapp.net"])
        lines = [
            f"let planning = {P}.plan_sessions([{devices}], "
            f"{P}.SessionSignalAddressing.Lookup, "
            f"[(\"15550000001\", \"100000000000001\"), "
            f"(\"16660000002\", \"100000000000002\"), "
            f"(\"18880000004\", \"100000000000004\")], "
            f"[\"100000000000001@lid.0\", \"16660000002:2@c.us.0\", "
            f"\"100000000000003:1@lid.0\"], false)",
        ]
        lines += plan_asserts(
            "planning",
            ["100000000000001@lid.0", "16660000002:2@c.us.0",
             "17770000003@c.us.0", "100000000000003:1@lid.0",
             "100000000000004@lid.0"],
            ["100000000000001@lid", None, None, None,
             "100000000000004@lid"],
            [2, 4],
            ["17770000003@s.whatsapp.net",
             "18880000004@s.whatsapp.net"])
        lines.append("assert planning.plan.device_count == 5")
        lines.append(
            f"assert planning.plan.device_fingerprint == "
            f"{P}.device_list_fingerprint([{devices}])")
        return lines
    if kind == "10e.plan_pq":
        devices = ", ".join(jid(s) for s in [
            "100000000000001@lid", "15550000001@s.whatsapp.net",
            "100000000000009:99@lid"])
        lines = [
            f"let planning = {P}.plan_sessions([{devices}], "
            f"{P}.SessionSignalAddressing.Lookup, "
            f"[(\"15550000001\", \"100000000000002\")], "
            f"[\"100000000000001@lid_pq.0\", \"100000000000001@lid.0\", "
            f"\"100000000000002@lid_pq.0\", "
            f"\"100000000000009:99@lid.0\"], true)",
        ]
        lines += plan_asserts(
            "planning",
            ["100000000000001@lid_pq.0", "100000000000002@lid_pq.0",
             "100000000000009:99@lid.0"],
            [None, "100000000000002@lid", None], [], [])
        lines.append(
            f"let classic = {P}.plan_sessions([{devices}], "
            f"{P}.SessionSignalAddressing.Lookup, "
            f"[(\"15550000001\", \"100000000000002\")], "
            f"[\"100000000000001@lid_pq.0\", \"100000000000001@lid.0\", "
            f"\"100000000000002@lid_pq.0\", "
            f"\"100000000000009:99@lid.0\"], false)")
        lines += plan_asserts(
            "classic",
            ["100000000000001@lid.0", "100000000000002@lid.0",
             "100000000000009:99@lid.0"],
            [None, "100000000000002@lid", None], [1],
            ["15550000001@s.whatsapp.net"])
        return lines
    if kind == "10e.plan_frozen":
        wire = jid("15550000001@s.whatsapp.net")
        frozen = jid("100000000000001@lid")
        other = jid("16660000002@s.whatsapp.net")
        lines = [
            f"let planning = {P}.plan_sessions([{wire}, {other}], "
            f"{P}.SessionSignalAddressing.Frozen([({wire}, {frozen})]), "
            f"[(\"16660000002\", \"100000000000002\")], "
            f"[\"15550000001@c.us.0\", \"100000000000002@lid.0\"], false)",
        ]
        lines += plan_asserts(
            "planning",
            ["100000000000001@lid.0", "100000000000002@lid.0"],
            ["100000000000001@lid", "100000000000002@lid"],
            [0], ["100000000000001@lid"])
        lines.append(
            f"let warm = {P}.plan_sessions([{wire}], "
            f"{P}.SessionSignalAddressing.Frozen([({wire}, {frozen})]), "
            f"[], [\"100000000000001@lid.0\"], false)")
        lines += plan_asserts(
            "warm", ["100000000000001@lid.0"],
            ["100000000000001@lid"], [], [])
        return lines
    if kind == "10e.plan_parallel":
        wire = jid("15550000001@s.whatsapp.net")
        lid = jid("100000000000001@lid")
        other = jid("16660000002:1@s.whatsapp.net")
        lines = [
            f"let planning = {P}.plan_sessions([{wire}, {other}], "
            f"{P}.SessionSignalAddressing.Parallel([{lid}, {other}]), "
            f"[], [\"100000000000001@lid.0\"], false)",
        ]
        lines += plan_asserts(
            "planning",
            ["100000000000001@lid.0", "16660000002:1@c.us.0"],
            ["100000000000001@lid", None], [1],
            ["16660000002:1@s.whatsapp.net"])
        lines.append(
            f"let degraded = {P}.plan_sessions([{wire}], "
            f"{P}.SessionSignalAddressing.Parallel([{lid}, {other}]), "
            f"[(\"15550000001\", \"100000000000009\")], "
            f"[\"100000000000009@lid.0\"], false)")
        lines += plan_asserts(
            "degraded", ["100000000000009@lid.0"],
            ["100000000000009@lid"], [], [])
        return lines
    if kind in ("10e.fetch_named", "10e.fetch_batch",
                "10e.fetch_failed"):
        d = [jid(s) for s in ["15550000001@s.whatsapp.net",
                              "15550000002:1@s.whatsapp.net",
                              "15550000003@s.whatsapp.net"]]
        devices = ", ".join(d)
        if kind == "10e.fetch_named":
            rejected = ", ".join(
                f"{P}.RejectedDevice {{ jid: {d[i]}, code: {code} }}"
                for i, code in ((0, 406), (1, 401), (2, 406)))
            return [
                f"let decision = {P}.prekey_fetch_decision([{devices}], "
                f"[0, 1, 2], [{devices}], "
                f"{P}.PrekeyFetchOutcome.Fetched([{rejected}], [{d[2]}]))",
                f"assert {P}.prekey_fetch_decision_code(decision) == "
                f"\"Proceed\"",
                "assert decision.had_unregistered",
                "assert decision.batch_refused == false",
                f"assert {P}.jid_list_renders(decision.rejected_devices) "
                f"== \"15550000001@s.whatsapp.net,"
                f"15550000003@s.whatsapp.net\"",
                "assert decision.server_named.len() == 3",
                "assert decision.counted == 0",
                f"assert {P}.DeviceEncryptionError.code(match "
                f"{P}.recorded_errors_primary_source(decision.recorded) "
                f"{{ Option.Some(x) => x, Option.None => "
                f"{P}.DeviceEncryptionError.TaskCanceled }}) == \"Resolver\"",
                "assert decision.recorded.first.is_none()",
            ]
        if kind == "10e.fetch_batch":
            server = (f"{P}.ServerErrorInfo {{ code: 406, text: \"\", "
                      f"error_type: Option.None, backoff: Option.None }}")
            return [
                f"let decision = {P}.prekey_fetch_decision([{devices}], "
                f"[0, 1], [{d[0]}, {d[1]}], "
                f"{P}.PrekeyFetchOutcome.BatchRefused(\"refused\", "
                f"Option.Some({server})))",
                f"assert {P}.prekey_fetch_decision_code(decision) == "
                f"\"Proceed\"",
                "assert decision.had_unregistered",
                "assert decision.batch_refused",
                "assert decision.counted == 2",
                "assert decision.rejected_devices.len() == 0",
                "assert decision.recorded.first_is_primary",
                f"assert {P}.DeviceEncryptionError.message(match "
                f"decision.recorded.first {{ Option.Some(x) => x, "
                f"Option.None => {P}.DeviceEncryptionError.TaskCanceled }})"
                f" == \"refused\"",
            ]
        server = (f"{P}.ServerErrorInfo {{ code: 500, text: \"err\", "
                  f"error_type: Option.None, backoff: Option.None }}")
        return [
            f"let decision = {P}.prekey_fetch_decision([{devices}], [0], "
            f"[{d[0]}], {P}.PrekeyFetchOutcome.Failed(\"timeout\", "
            f"Option.Some({server})))",
            f"assert {P}.prekey_fetch_decision_code(decision) == \"Fail\"",
            "assert decision.had_unregistered == false",
            "assert decision.batch_refused == false",
            f"assert {P}.SessionSetupError.message(match decision.failure "
            f"{{ Option.Some(x) => x, Option.None => "
            f"{P}.SessionSetupError.Signal(\"\") }}) == \"timeout\"",
        ]
    if kind == "10e.chunks":
        return [
            f"assert {P}.encrypt_chunk_bounds(0, 16).len() == 0",
            f"assert {P}.encrypt_chunk_bounds(1, 16).len() == 1",
            f"let bounds = {P}.encrypt_chunk_bounds(17, 16)",
            "assert bounds.len() == 16",
            "assert bounds[0].0 == 0 && bounds[0].1 == 1",
            "assert bounds[14].0 == 14 && bounds[14].1 == 15",
            "assert bounds[15].0 == 15 && bounds[15].1 == 17",
            f"let big = {P}.encrypt_chunk_bounds(100, 16)",
            "assert big.len() == 16",
            "assert big[0].0 == 0 && big[0].1 == 6",
            "assert big[15].0 == 93 && big[15].1 == 100",
            f"assert {P}.encrypt_inline(5)",
            f"assert {P}.encrypt_inline(6) == false",
            f"assert {P}.encrypt_inline(0)",
        ]
    return gen_10e_stanza(fx, check)


def gen_10e_stanza(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10e.resolved_group":
        wire = jid("15550000001@s.whatsapp.net")
        plain = jid("100000000000007:2@lid")
        frozen = jid("100000000000001@lid")
        absent = jid("15550000099@s.whatsapp.net")
        own = jid("15550000009@s.whatsapp.net")
        return [
            f"let raw = {P}.resolved_group_devices_new([{wire}, {plain}, "
            f"{wire}])",
            f"assert {P}.jid_list_renders(raw.devices) == "
            f"\"15550000001@s.whatsapp.net,100000000000007:2@lid,"
            f"15550000001@s.whatsapp.net\"",
            f"let resolved = {P}.resolved_group_devices_with_frozen("
            f"[{wire}, {plain}, {wire}], [({wire}, {frozen}), "
            f"({wire}, {frozen}), ({absent}, "
            f"{jid('100000000000099@lid')}), ({plain}, {plain})])",
            f"assert {P}.jid_list_renders(resolved.devices) == "
            f"\"100000000000007:2@lid,15550000001@s.whatsapp.net\"",
            "assert resolved.frozen.len() == 1",
            f"assert fx_jid_render({P}.resolved_group_frozen_for("
            f"resolved, {wire})) == \"100000000000001@lid\"",
            f"assert {P}.resolved_group_frozen_for(resolved, {plain})"
            f".is_none()",
            f"assert {P}.resolved_group_frozen_for(resolved, {absent})"
            f".is_none()",
            f"let plain_set = {P}.resolved_group_devices_new("
            f"[{plain}, {wire}])",
            f"assert fx_opt_str({P}.resolved_group_phash(resolved, {own}))"
            f" == fx_opt_str({P}.resolved_group_phash(plain_set, {own}))",
            f"assert {P}.resolved_group_phash(resolved, {own}).is_some()",
            f"assert {P}.resolved_group_debug(resolved) == "
            f"\"ResolvedGroupDevices {{ devices: 2, "
            f"frozen_signal_addresses: 1, phash_warm: false }}\"",
        ]
    if kind == "10e.resolved_dm":
        own = jid("15550000009@s.whatsapp.net")
        own_lid = jid("100000000000009@lid")
        all_devices = ", ".join(jid(s) for s in [
            "15550000001@s.whatsapp.net", "15550000001:1@s.whatsapp.net",
            "15550000009@s.whatsapp.net", "15550000009:2@s.whatsapp.net",
            "100000000000009:3@lid"])
        return [
            f"let resolved = {P}.resolved_dm_devices_new("
            f"[{all_devices}], {own}, Option.Some({own_lid}))",
            f"assert {P}.jid_list_renders("
            f"{P}.resolved_dm_recipient_devices(resolved)) == "
            f"\"15550000001@s.whatsapp.net,"
            f"15550000001:1@s.whatsapp.net\"",
            f"assert {P}.jid_list_renders("
            f"{P}.resolved_dm_own_other_devices(resolved)) == "
            f"\"100000000000009:3@lid,15550000009:2@s.whatsapp.net\"",
            f"assert {P}.resolved_dm_devices(resolved).len() == 4",
            f"let hashed = {P}.resolved_dm_phash(resolved)",
            "assert hashed.1.is_some()",
            f"let hashed2 = {P}.resolved_dm_phash(hashed.0)",
            "assert fx_opt_str(hashed.1) == fx_opt_str(hashed2.1)",
            f"assert {P}.resolved_dm_debug(hashed.0) == "
            f"\"ResolvedDmDevices {{ devices: 4, recipients: 2, "
            f"phash_warm: true }}\"",
            f"let refused = {P}.resolved_dm_signal_or_init(resolved, "
            f"{P}.DmSignalAddressing {{ encryption: [{own}], "
            f"lock_keys: [] }})",
            "assert refused.1.is_some()",
            "assert refused.0.signal.is_none()",
            f"let addressing = {P}.DmSignalAddressing {{ encryption: "
            f"{P}.resolved_dm_devices(resolved), lock_keys: [{own}] }}",
            f"let installed = {P}.resolved_dm_signal_or_init(resolved, "
            f"addressing)",
            "assert installed.1.is_none()",
            "assert installed.0.signal.is_some()",
            f"let again = {P}.resolved_dm_signal_or_init(installed.0, "
            f"{P}.DmSignalAddressing {{ encryption: "
            f"{P}.resolved_dm_devices(resolved), lock_keys: [] }})",
            "assert again.1.is_none()",
            f"let kept = match again.0.signal {{ Option.Some(s) => s, "
            f"Option.None => addressing }}",
            "assert kept.lock_keys.len() == 1",
        ]
    if kind == "10e.dm_node":
        to = jid("100000000000001@lid")
        pn = jid("15550000001@s.whatsapp.net")
        participant = (f"{P}.stanza_node(\"to\", [{P}.StanzaAttr "
                       f"{{ key: \"jid\", value: \"x\" }}], [])")
        return [
            f"let node = {P}.dm_stanza_node({to}, \"MSG1\", \"text\", "
            f"Option.Some({pn}), Option.Some("
            f"{P}.edit_attribute_parse(\"1\")), [{participant}], "
            f"Option.Some([1, 2]), Option.Some("
            f"{P}.stanza_empty_node(\"reporting\", [])), "
            f"[{P}.stanza_empty_node(\"meta\", [])])",
            f"assert {P}.stanza_render(node) == {q('<message to=' + chr(34) + '100000000000001@lid' + chr(34) + ' id=' + chr(34) + 'MSG1' + chr(34) + ' type=' + chr(34) + 'text' + chr(34) + ' peer_recipient_pn=' + chr(34) + '15550000001@s.whatsapp.net' + chr(34) + ' edit=' + chr(34) + '1' + chr(34) + '><participants><to jid=' + chr(34) + 'x' + chr(34) + '></to></participants><device-identity>0102</device-identity><reporting/><meta/></message>')}",
            f"let plain = {P}.dm_stanza_node({to}, \"MSG2\", \"media\", "
            f"Option.None, Option.Some({P}.edit_attribute_parse(\"\")), "
            f"[], Option.None, Option.None, [])",
            f"assert {P}.stanza_render(plain) == {q('<message to=' + chr(34) + '100000000000001@lid' + chr(34) + ' id=' + chr(34) + 'MSG2' + chr(34) + ' type=' + chr(34) + 'media' + chr(34) + '><participants></participants></message>')}",
        ]
    if kind == "10e.dm_decisions":
        own = jid("15550000009@s.whatsapp.net")
        own_lid = jid("100000000000009@lid")
        peer = jid("15550000001@s.whatsapp.net")
        fn = f"{P}.dm_fanout_decision"
        return [
            f"assert {P}.dm_fanout_decision_code({fn}(2, 0, {peer}, "
            f"{own}, Option.Some({own_lid}), false, 1, 0, 3)) == "
            f"\"EncryptionFailed\"",
            f"assert {P}.dm_fanout_decision_code({fn}(0, 0, {peer}, "
            f"{own}, Option.Some({own_lid}), false, 1, 0, 1)) == "
            f"\"Unresolved\"",
            f"assert {P}.dm_fanout_decision_code({fn}(0, 0, {peer}, "
            f"{own}, Option.Some({own_lid}), true, 1, 1, 1)) == "
            f"\"Proceed\"",
            f"assert {P}.dm_fanout_decision_code({fn}(0, 0, {peer}, "
            f"{own}, Option.Some({own_lid}), true, 0, 0, 0)) == "
            f"\"Unresolved\"",
            f"assert {P}.dm_fanout_decision_code({fn}(0, 0, {own}, "
            f"{own}, Option.Some({own_lid}), false, 0, 0, 0)) == "
            f"\"Proceed\"",
            f"assert {P}.dm_fanout_decision_code({fn}(0, 0, {own_lid}, "
            f"{own}, Option.Some({own_lid}), false, 1, 0, 1)) == "
            f"\"NoOwnDevice\"",
            f"assert {P}.dm_fanout_decision_code({fn}(2, 2, {peer}, "
            f"{own}, Option.None, false, 0, 2, 2)) == \"Proceed\"",
            f"assert fx_opt_vec_hex({P}.dm_device_identity_lenient("
            f"true, Option.None, {P}.SenderIdentityRole.Companion)) == "
            f"\"<none>\"",
            f"assert fx_opt_vec_hex({P}.dm_device_identity_lenient("
            f"true, Option.Some([9]), {P}.SenderIdentityRole.Companion)) "
            f"== \"09\"",
            f"let split = {P}.dm_recipient_address_split("
            f"Option.Some([{peer}, {own}, {own_lid}]), 3, 1)",
            "assert split.0.len() == 1 && split.1.len() == 2",
            f"let nosplit = {P}.dm_recipient_address_split("
            f"Option.Some([{peer}]), 3, 1)",
            "assert nosplit.0.len() == 0 && nosplit.1.len() == 0",
            f"assert {P}.dm_message_secret_decision(true, "
            f"Option.Some([1])).is_none()",
            f"assert fx_opt_vec_hex({P}.dm_message_secret_decision("
            f"false, Option.Some([1]))) == \"01\"",
        ]
    if kind == "10e.group_node":
        group = jid("120363000000000001@g.us")
        status = jid("status@broadcast")
        own = jid("15550000009@s.whatsapp.net")
        own_lid = jid("100000000000009@lid")
        enc = f"{P}.group_enc_node([1, 2], Option.Some(\"image\"), true)"
        return [
            f"assert {P}.stanza_render({enc}) == {q('<enc v=' + chr(34) + '2' + chr(34) + ' type=' + chr(34) + 'skmsg' + chr(34) + ' mediatype=' + chr(34) + 'image' + chr(34) + ' decrypt-fail=' + chr(34) + 'hide' + chr(34) + '>0102</enc>')}",
            f"let node = {P}.group_stanza_node({group}, \"G1\", \"media\", "
            f"{P}.AddressingMode.Lid, Option.Some("
            f"{P}.edit_attribute_parse(\"8\")), Option.Some(\"2:abcd\"), "
            f"[{enc}])",
            f"assert {P}.stanza_render(node) == {q('<message to=' + chr(34) + '120363000000000001@g.us' + chr(34) + ' id=' + chr(34) + 'G1' + chr(34) + ' type=' + chr(34) + 'media' + chr(34) + ' addressing_mode=' + chr(34) + 'lid' + chr(34) + ' edit=' + chr(34) + '8' + chr(34) + ' phash=' + chr(34) + '2:abcd' + chr(34) + '><enc v=' + chr(34) + '2' + chr(34) + ' type=' + chr(34) + 'skmsg' + chr(34) + ' mediatype=' + chr(34) + 'image' + chr(34) + ' decrypt-fail=' + chr(34) + 'hide' + chr(34) + '>0102</enc></message>')}",
            f"let status_node = {P}.group_stanza_node({status}, \"S1\", "
            f"\"text\", {P}.AddressingMode.Pn, Option.None, Option.None, "
            f"[{P}.group_enc_node([3], Option.None, false)])",
            f"assert {P}.stanza_render(status_node) == {q('<message to=' + chr(34) + 'status@broadcast' + chr(34) + ' id=' + chr(34) + 'S1' + chr(34) + ' type=' + chr(34) + 'text' + chr(34) + '><enc v=' + chr(34) + '2' + chr(34) + ' type=' + chr(34) + 'skmsg' + chr(34) + '>03</enc></message>')}",
            f"assert {renders(f'{P}.group_own_sending_jid({P}.AddressingMode.Lid, {own}, {own_lid})')} == \"100000000000009@lid\"",
            f"assert {renders(f'{P}.group_own_sending_jid({P}.AddressingMode.Pn, {own}, {own_lid})')} == \"15550000009@s.whatsapp.net\"",
        ]
    if kind == "10e.group_decisions":
        d1 = jid("15550000001@s.whatsapp.net")
        d2 = jid("15550000002:1@s.whatsapp.net")
        best = f"{P}.SenderKeyDistributionPolicy.BestEffort"
        required = f"{P}.SenderKeyDistributionPolicy.Required"
        primary = f"{P}.SenderKeyDistributionPolicy.PrimaryRequired"
        fn = f"{P}.group_distribution_decision"
        return [
            f"assert {P}.group_distribution_decision_code({fn}("
            f"Option.None, false, {best})) == \"None\"",
            f"assert {P}.group_distribution_decision_code({fn}("
            f"Option.Some([]), false, {best})) == \"None\"",
            f"assert {P}.group_distribution_decision_code({fn}("
            f"Option.Some([{d1}]), false, {best})) == \"Targets\"",
            f"assert {P}.group_distribution_decision_code({fn}("
            f"Option.None, true, {best})) == \"Resolve\"",
            f"assert {P}.group_distribution_decision_code({fn}("
            f"Option.None, false, {required})) == \"MissingTargets\"",
            f"assert {P}.group_distribution_decision_code({fn}("
            f"Option.Some([]), true, {required})) == \"MissingTargets\"",
            f"assert {P}.group_setup_failure_code("
            f"{P}.group_session_setup_failure({primary}, true, 500)) == "
            f"\"RequiredDistribution\"",
            f"assert {P}.group_setup_failure_code("
            f"{P}.group_session_setup_failure({primary}, false, 500)) == "
            f"\"Continue\"",
            f"assert {P}.group_setup_failure_code("
            f"{P}.group_session_setup_failure({required}, false, 500)) == "
            f"\"SessionSetup\"",
            f"let cont = {P}.group_session_setup_failure({best}, true, 406)",
            f"assert {P}.group_setup_failure_code(cont) == \"Continue\"",
            "assert cont.had_unregistered",
            f"let cont2 = {P}.group_session_setup_failure({best}, true, 500)",
            "assert cont2.had_unregistered == false",
            f"assert fx_opt_vec_hex({P}.group_device_identity({best}, "
            f"true, Option.None, {P}.SenderIdentityRole.Companion)?) == "
            f"\"<none>\"",
            f"assert fx_opt_vec_hex({P}.group_device_identity({primary}, "
            f"true, Option.None, {P}.SenderIdentityRole.Companion)?) == "
            f"\"<none>\"",
            f"assert {outcome(f'{P}.group_device_identity({required}, true, Option.None, {P}.SenderIdentityRole.Companion)', 'DeviceIdentityError')} == \"MissingAccount\"",
            f"assert {P}.jid_list_renders({P}.group_skdm_report_devices("
            f"true, [{d1}, {d2}], [{d2}])) == "
            f"\"15550000002:1@s.whatsapp.net\"",
            f"assert {P}.jid_list_renders({P}.group_skdm_report_devices("
            f"false, [{d1}, {d2}], [{d2}])) == "
            f"\"15550000002:1@s.whatsapp.net\"",
            f"assert {P}.jid_list_renders({P}.group_skdm_report_devices("
            f"false, [{d1}, {d2}], [{d1}, {d2}])) == "
            f"\"15550000001@s.whatsapp.net,15550000002:1@s.whatsapp.net\"",
        ]
    if kind == "10e.group_required":
        d1 = jid("15550000001@s.whatsapp.net")
        d2 = jid("15550000002:1@s.whatsapp.net")
        d3 = jid("15550000003@s.whatsapp.net")
        best = f"{P}.SenderKeyDistributionPolicy.BestEffort"
        required = f"{P}.SenderKeyDistributionPolicy.Required"
        primary = f"{P}.SenderKeyDistributionPolicy.PrimaryRequired"
        fn = f"{P}.group_required_distribution_check"
        err = f"Option.Some({P}.DeviceEncryptionError.TaskCanceled)"
        return [
            f"assert {fn}({best}, [{d1}], [], {err}, false, false, "
            f"[], {P}.AddressingMode.Pn, []).is_none()",
            f"let gate = match {fn}({primary}, [{d1}, {d2}], [{d2}], "
            f"{err}, true, true, [{d1}], {P}.AddressingMode.Pn, []) "
            f"{{ Option.Some(g) => g, Option.None => "
            f"{P}.RequiredDistributionGate {{ cause_code: \"\", "
            f"encrypted: 0, required: 0, stale_users: [], "
            f"primary_source_code: \"\" }} }}",
            "assert gate.cause_code == \"PrimaryIncomplete\"",
            "assert gate.encrypted == 0 && gate.required == 1",
            "assert gate.stale_users.len() == 1",
            "assert gate.stale_users[0] == \"15550000001\"",
            "assert gate.primary_source_code == \"TaskCanceled\"",
            f"assert {fn}({primary}, [{d1}, {d2}], [{d1}], {err}, "
            f"false, false, [], {P}.AddressingMode.Pn, []).is_none()",
            f"let gate2 = match {fn}({required}, [{d1}, {d3}], [{d1}], "
            f"Option.None, false, false, [], {P}.AddressingMode.Pn, []) "
            f"{{ Option.Some(g) => g, Option.None => gate }}",
            "assert gate2.cause_code == \"Incomplete\"",
            "assert gate2.encrypted == 1 && gate2.required == 2",
            f"let gate3 = match {fn}({required}, [{d1}], [{d1}], {err}, "
            f"false, false, [], {P}.AddressingMode.Pn, []) "
            f"{{ Option.Some(g) => g, Option.None => gate }}",
            "assert gate3.cause_code == \"Device\"",
            f"assert {fn}({required}, [{d1}], [{d1}], Option.None, "
            f"false, false, [], {P}.AddressingMode.Pn, []).is_none()",
        ]
    if kind == "10e.peer_node":
        to = jid("15550000009@s.whatsapp.net")
        opts = f"{P}.peer_options_high_force_on_demand()"
        return [
            f"let node = {P}.peer_stanza_node({to}, \"P1\", \"pkmsg\", "
            f"[1, 2], Option.Some([3]), {opts})",
            f"assert {P}.stanza_render(node) == {q('<message to=' + chr(34) + '15550000009@s.whatsapp.net' + chr(34) + ' id=' + chr(34) + 'P1' + chr(34) + ' type=' + chr(34) + 'text' + chr(34) + ' category=' + chr(34) + 'peer' + chr(34) + ' push_priority=' + chr(34) + 'high_force' + chr(34) + ' privacy_sensitive=' + chr(34) + '1' + chr(34) + '><meta appdata=' + chr(34) + 'default' + chr(34) + '/><enc v=' + chr(34) + '2' + chr(34) + ' type=' + chr(34) + 'pkmsg' + chr(34) + '>0102</enc><device-identity>03</device-identity></message>')}",
            f"let plain = {P}.peer_stanza_node({to}, \"P2\", \"msg\", [4], "
            f"Option.None, {P}.peer_options_default())",
            f"assert {P}.stanza_render(plain).contains(\"privacy_sensitive\") == false",
            f"assert {outcome(f'{P}.peer_preflight({P}.SenderIdentityRole.Companion, false, true)', 'PeerStanzaError')} == \"MissingDeviceIdentity\"",
            f"assert {outcome(f'{P}.peer_preflight({P}.SenderIdentityRole.Companion, false, false)', 'PeerStanzaError')} == \"ok\"",
            f"assert {outcome(f'{P}.peer_preflight({P}.SenderIdentityRole.Companion, true, true)', 'PeerStanzaError')} == \"ok\"",
            f"assert {outcome(f'{P}.peer_preflight({P}.SenderIdentityRole.Unknown, true, false)', 'PeerStanzaError')} == \"DeviceIdentity\"",
            f"assert {P}.PeerStanzaError.message({P}.PeerStanzaError.MissingDeviceIdentity) == \"peer pkmsg requires <device-identity> (account is None); refusing before message_encrypt to avoid advancing the sender chain\"",
            f"assert {P}.PeerStanzaError.message({P}.PeerStanzaError.UnexpectedCiphertext) == \"unexpected peer encryption message type\"",
        ]
    if kind == "10e.status_participants":
        participants = ", ".join(jid(s) for s in [
            "15550000001:2@s.whatsapp.net", "15550000002@s.whatsapp.net",
            "15550000003:1@s.whatsapp.net"])
        return [
            f"let stanza = {P}.stanza_node(\"message\", [], "
            f"[{P}.stanza_node(\"participants\", [], "
            f"[{P}.stanza_node(\"to\", [{P}.StanzaAttr {{ key: \"jid\", "
            f"value: \"15550000001:2@s.whatsapp.net\" }}], "
            f"[{P}.stanza_empty_node(\"enc\", [])])]), "
            f"{P}.stanza_empty_node(\"enc\", [])])",
            f"let out = {P}.ensure_status_participants(stanza, "
            f"[{participants}])",
            f"assert {P}.stanza_render(out) == {q('<message><participants><to jid=' + chr(34) + '15550000001:2@s.whatsapp.net' + chr(34) + '><enc/></to><to jid=' + chr(34) + '15550000002@s.whatsapp.net' + chr(34) + '></to><to jid=' + chr(34) + '15550000003@s.whatsapp.net' + chr(34) + '></to></participants><enc/></message>')}",
            f"let bare = {P}.stanza_node(\"message\", [], "
            f"[{P}.stanza_empty_node(\"enc\", [])])",
            f"let out2 = {P}.ensure_status_participants(bare, "
            f"[{jid('15550000001:2@s.whatsapp.net')}])",
            f"assert {P}.stanza_render(out2) == {q('<message><participants><to jid=' + chr(34) + '15550000001@s.whatsapp.net' + chr(34) + '></to></participants><enc/></message>')}",
            f"let bytes_stanza = {P}.stanza_bytes_node(\"message\", [], [1])",
            f"let out3 = {P}.ensure_status_participants(bytes_stanza, "
            f"[{jid('15550000001@s.whatsapp.net')}])",
            f"assert {P}.stanza_render(out3) == {q('<message><participants><to jid=' + chr(34) + '15550000001@s.whatsapp.net' + chr(34) + '></to></participants></message>')}",
        ]
    return gen_10e_ab_payload(fx, check)


def ab_prop(name, code, type_name, default_kind, default):
    if default_kind == "Bool":
        default_expr = f"{P}.AbDefault.Bool({b(default)})"
    elif default_kind == "Int":
        default_expr = f"{P}.AbDefault.Int({default})"
    else:
        default_expr = f"{P}.AbDefault.Str({q(default)})"
    return (f"{P}.AbProp {{ name: {q(name)}, code: {code}, "
            f"value_type: {P}.AbPropType.{type_name}, "
            f"default: {default_expr} }}")


def gen_10e_ab_payload(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10e.ab_watched":
        lines = [f"assert {P}.ab_watched_props().len() == 40",
                 f"assert {P}.ab_pq_codes().len() == 4"]
        for i, prop in enumerate(fx["watched"]):
            lines.append(
                f"assert {P}.ab_watched_props()[{i}].name == "
                f"{q(prop['name'])}")
            lines.append(
                f"assert {P}.ab_watched_props()[{i}].code == {prop['code']}")
            lines.append(
                f"assert {P}.AbPropType.code("
                f"{P}.ab_watched_props()[{i}].value_type) == "
                f"{q(prop['type'])}")
            lines.append(
                f"assert {P}.ab_default_render("
                f"{P}.ab_watched_props()[{i}].default) == "
                f"{q(prop['default_kind'] + ':' + str(prop['default']).lower() if isinstance(prop['default'], bool) else prop['default_kind'] + ':' + str(prop['default']))}")
            lines.append(f"assert {P}.ab_is_builtin({prop['code']})")
        for i, code in enumerate(fx["pq_codes"]):
            lines.append(f"assert {P}.ab_pq_codes()[{i}] == {code}")
            lines.append(f"assert {P}.ab_is_builtin({code})")
        lines.append(f"assert {P}.ab_is_builtin(99999) == false")
        return lines
    if kind == "10e.ab_interest":
        custom = ab_prop("custom", 100, "Bool", "Bool", False)
        builtin = ab_prop("tctoken_duration", 865, "Int", "Int", 604800)
        return [
            f"let state = {P}.ab_props_new()",
            f"assert {P}.ab_interest(state).len() == 40",
            f"let state = {P}.ab_watch(state, {custom})",
            f"let state = {P}.ab_watch(state, {builtin})",
            f"let state = {P}.ab_watch_many(state, [{custom}, "
            f"{ab_prop('other', 200, 'Bool', 'Bool', False)}])",
            "assert state.extra_interest.len() == 2",
            f"assert {P}.ab_interest(state).len() == 42",
            f"assert {P}.ab_interest(state).contains(100)",
            f"assert {P}.ab_interest(state).contains(865)",
            f"let pq = {P}.ab_set_pq_interest({P}.ab_props_new(), true)",
            f"assert {P}.ab_interest(pq).len() == 40",
            f"assert {P}.ab_watch_eligible(state, {custom})",
            f"assert {P}.ab_watch_eligible(state, {builtin})",
            f"assert {P}.ab_watch_eligible(state, "
            f"{ab_prop('nope', 300, 'Bool', 'Bool', False)}) == false",
        ]
    if kind == "10e.ab_apply":
        custom = ab_prop("custom", 100, "Bool", "Bool", False)
        other = ab_prop("other", 200, "Bool", "Bool", False)
        return [
            f"let state = {P}.ab_watch_many({P}.ab_props_new(), "
            f"[{custom}, {other}])",
            f"let state = {P}.ab_apply_props(state, false, "
            f"[(100, \"1\"), (200, \"0\"), (300, \"ignored\"), "
            f"(865, \"604800\")])",
            f"assert {P}.ab_is_seeded(state)",
            f"assert fx_opt_str({P}.ab_get(state, {custom})) == \"1\"",
            f"assert {P}.ab_get(state, "
            f"{ab_prop('nope', 300, 'Bool', 'Bool', False)}).is_none()",
            "assert state.applied_in_generation",
            f"let state = {P}.ab_begin_generation(state, 1)",
            "assert state.applied_in_generation == false",
            f"assert {P}.ab_is_seeded(state)",
            f"assert fx_opt_str({P}.ab_get(state, {custom})) == \"1\"",
            f"let stale = {P}.ab_apply_props_for_generation(state, 0, "
            f"state.interest_revision, false, [(100, \"0\")])",
            "assert stale.1.is_none()",
            f"assert fx_opt_str({P}.ab_get(stale.0, {custom})) == \"1\"",
            "assert stale.0.applied_in_generation == false",
            f"let applied = {P}.ab_apply_props_for_generation(stale.0, 1, "
            f"stale.0.interest_revision, true, [(100, \"0\")])",
            "assert applied.1.is_some()",
            f"assert fx_opt_str({P}.ab_get(applied.0, {custom})) == \"0\"",
            f"assert fx_opt_str({P}.ab_get(applied.0, {other})) == \"0\"",
            "assert applied.0.applied_in_generation",
            f"let snap = {P}.ab_snapshot(applied.0)",
            "assert snap.seeded && snap.applied_in_generation",
            f"let full = {P}.ab_apply_props(applied.0, false, "
            f"[(200, \"1\")])",
            f"assert {P}.ab_get(full, {custom}).is_none()",
            f"assert fx_opt_str({P}.ab_get(full, {other})) == \"1\"",
        ]
    if kind == "10e.ab_seed":
        pq_prop = ab_prop("pq_keys_upload", 21198, "Bool", "Bool", False)
        return [
            f"let state = {P}.ab_apply_props({P}.ab_props_new(), false, "
            f"[(21198, \"1\")])",
            f"assert {P}.ab_is_seeded(state)",
            f"assert fx_opt_str({P}.ab_get(state, {pq_prop})) == \"1\"",
            f"let state = {P}.ab_invalidate_seed(state)",
            f"assert {P}.ab_is_seeded(state) == false",
            f"assert {P}.ab_snapshot(state).seeded",
            "assert state.interest_revision == 1",
            f"let stale = {P}.ab_apply_props_for_generation(state, 0, 0, "
            f"false, [(21198, \"0\")])",
            f"assert {P}.ab_is_seeded(stale.0) == false",
            f"assert fx_opt_str({P}.ab_get(stale.0, {pq_prop})) == \"0\"",
            f"let fresh = {P}.ab_apply_props_for_generation(stale.0, 0, 1, "
            f"false, [(21198, \"1\")])",
            f"assert {P}.ab_is_seeded(fresh.0)",
            f"let admitted = {P}.ab_admit_pq_read({P}.ab_props_new())",
            "assert admitted.pq_reads_admitted == 1",
            f"assert {P}.ab_watch_eligible(admitted, {pq_prop})",
            f"let ended = {P}.ab_end_pq_read(admitted)",
            "assert ended.pq_reads_admitted == 0",
            f"let pq_on = {P}.ab_set_pq_interest({P}.ab_props_new(), true)",
            f"assert {P}.ab_watch_eligible(pq_on, {pq_prop})",
        ]
    if kind == "10e.ab_bool":
        value, expect = fx["ab_bool_values"][case]
        prop = ab_prop("flag", 100, "Bool", "Bool", True)
        lines = [
            f"let state = {P}.ab_watch({P}.ab_props_new(), {prop})",
            f"let state = {P}.ab_apply_props(state, false, "
            f"[(100, {q(value)})])",
            f"let snap = {P}.ab_snapshot(state)",
        ]
        if expect is None:
            lines.append(
                f"assert {P}.ab_snapshot_get_bool(snap, {prop}).is_none()")
            lines.append(
                f"assert {P}.ab_snapshot_is_enabled(snap, {prop}) == false")
            lines.append(
                f"assert {P}.ab_get_bool(state, {prop}) == "
                f"Option.Some(false)")
            lines.append(f"assert {P}.ab_is_enabled(state, {prop}) == false")
        else:
            lines.append(
                f"assert {P}.ab_snapshot_get_bool(snap, {prop}) == "
                f"Option.Some({b(expect)})")
            lines.append(
                f"assert {P}.ab_snapshot_is_enabled(snap, {prop}) == "
                f"{b(expect)}")
            lines.append(
                f"assert {P}.ab_get_bool(state, {prop}) == "
                f"Option.Some({b(expect)})")
            lines.append(
                f"assert {P}.ab_is_enabled(state, {prop}) == {b(expect)}")
        return lines
    if kind == "10e.ab_int":
        value, expect = fx["ab_int_values"][case]
        prop = ab_prop("count", 100, "Int", "Int", 7)
        lines = [
            f"let state = {P}.ab_watch({P}.ab_props_new(), {prop})",
            f"let state = {P}.ab_apply_props(state, false, "
            f"[(100, {q(value)})])",
            f"let snap = {P}.ab_snapshot(state)",
        ]
        if expect is None:
            lines.append(
                f"assert {P}.ab_snapshot_get_int(snap, {prop}).is_none()")
            lines.append(f"assert {P}.ab_get_int(state, {prop}) == 7")
        else:
            lines.append(
                f"assert {P}.ab_snapshot_get_int(snap, {prop}) == "
                f"Option.Some({expect})")
            lines.append(
                f"assert {P}.ab_get_int(state, {prop}) == {expect}")
        return lines
    if kind == "10e.ab_defaults":
        on = ab_prop("on", 100, "Bool", "Bool", True)
        off = ab_prop("off", 101, "Bool", "Bool", False)
        count = ab_prop("count", 102, "Int", "Int", 7)
        text = ab_prop("text", 103, "Str", "Str", "hi")
        return [
            f"let state = {P}.ab_watch_many({P}.ab_props_new(), "
            f"[{on}, {off}, {count}, {text}])",
            f"let snap = {P}.ab_snapshot(state)",
            f"assert {P}.ab_snapshot_get_bool(snap, {on}) == "
            f"Option.Some(true)",
            f"assert {P}.ab_snapshot_get_bool(snap, {off}) == "
            f"Option.Some(false)",
            f"assert {P}.ab_snapshot_get_int(snap, {count}) == "
            f"Option.Some(7)",
            f"assert {P}.ab_snapshot_get_bool(snap, {count}).is_none()",
            f"assert {P}.ab_snapshot_get_int(snap, {on}).is_none()",
            f"assert {P}.ab_snapshot_is_enabled(snap, {on})",
            f"assert {P}.ab_get_bool(state, {on}).is_none()",
            f"assert {P}.ab_is_enabled(state, {on})",
            f"assert {P}.ab_is_enabled(state, {off}) == false",
            f"assert {P}.ab_get_int(state, {count}) == 7",
            f"assert {P}.ab_get_int(state, {on}) == 0",
            f"assert {P}.ab_get(state, {text}).is_none()",
        ]
    if kind == "10e.ab_service":
        prop = ab_prop("custom", 100, "Bool", "Bool", False)
        return [
            f"provide {{ {P}.AbPropsStore.Memory("
            f"{P}.memory_ab_props()) }} {{",
            f"    {P}.ab_store_watch({prop})",
            f"    assert {P}.ab_store_get({prop}).is_none()",
            f"    {P}.ab_store_apply(false, [(100, \"true\")])",
            f"    assert fx_opt_str({P}.ab_store_get({prop})) == \"true\"",
            f"    assert {P}.ab_store_is_enabled({prop})",
            f"    assert {P}.ab_store_get_bool({prop}) == "
            f"Option.Some(true)",
            f"    assert {P}.ab_store_snapshot().seeded",
            f"    {P}.ab_store_begin_generation(2)",
            f"    assert {P}.ab_store_snapshot().applied_in_generation "
            f"== false",
            "}",
        ]
    if kind == "10e.payload_tables":
        lines = []
        for type_name, table in (
                ("UserAgentPlatform", fx["platform"]),
                ("WebSubPlatform", fx["web_sub"]),
                ("ReleaseChannel", fx["release"]),
                ("ConnectType", fx["connect_type"]),
                ("ConnectReason", fx["connect_reason"]),
                ("DevicePropsPlatformType", fx["props_platform"])):
            fn = {
                "UserAgentPlatform": "user_agent_platform",
                "WebSubPlatform": "web_sub_platform",
                "ReleaseChannel": "release_channel",
                "ConnectType": "connect_type",
                "ConnectReason": "connect_reason",
                "DevicePropsPlatformType": "device_props_platform_type",
            }[type_name]
            lines.append(f"assert {P}.{fn}_table().len() == {len(table)}")
            for i, (name, code) in enumerate(table):
                lines.append(
                    f"assert {P}.{fn}_table()[{i}].0 == {q(name)}")
                lines.append(
                    f"assert {P}.{fn}_table()[{i}].1 == {code}")
                lines.append(
                    f"assert {P}.{fn}_code_of({q(name)}) == "
                    f"Option.Some({code})")
                lines.append(
                    f"assert fx_opt_str({P}.{fn}_name_of({code})) == "
                    f"{q(name)}")
            lines.append(f"assert {P}.{fn}_code_of(\"NOPE\").is_none()")
            lines.append(f"assert {P}.{fn}_name_of(99999).is_none()")
        return lines
    if kind == "10e.profiles":
        return [
            f"let web = {P}.client_profile_web()",
            "assert web.platform == 14",
            "assert web.device == \"Desktop\"",
            "assert web.os_version == \"0.1.0\"",
            "assert web.manufacturer == \"\"",
            "assert web.include_web_info",
            "assert web.web_sub_platform == 0",
            "assert web.passive_login == false",
            "assert web.phone_id.is_none()",
            "assert web.locale_language == \"en\"",
            "assert web.locale_country == \"US\"",
            f"let desktop = {P}.client_profile_web_with_sub_platform(5)",
            "assert desktop.platform == 14 && desktop.include_web_info",
            "assert desktop.web_sub_platform == 5",
            f"let android = {P}.client_profile_android(\"13\")",
            "assert android.platform == 0 && android.device == \"Smartphone\"",
            "assert android.os_version == \"13\"",
            "assert android.include_web_info == false",
            f"let smb = {P}.client_profile_smb_android(\"14\")",
            "assert smb.platform == 10 && smb.include_web_info == false",
            f"let ios = {P}.client_profile_ios(\"17.4\")",
            "assert ios.platform == 1 && ios.device == \"iPhone\"",
            "assert ios.manufacturer == \"Apple\"",
            "assert ios.include_web_info == false",
            f"let macos = {P}.client_profile_macos(\"14\")",
            "assert macos.platform == 24 && macos.manufacturer == \"Apple\"",
            "assert macos.include_web_info == false",
            f"let windows = {P}.client_profile_windows(\"11\")",
            "assert windows.platform == 13 && windows.device == \"Desktop\"",
            "assert windows.manufacturer == \"\"",
            "assert windows.include_web_info == false",
            f"assert {P}.client_profile_default().platform == 14",
        ]
    if kind == "10e.payload_base":
        return [
            f"let payload = {P}.build_base_client_payload("
            f"{P}.wa_web_version(), {P}.client_profile_web())",
            "assert payload.username.is_none()",
            "assert payload.passive.is_none()",
            "assert payload.user_agent.platform == 14",
            "assert payload.user_agent.release_channel == 0",
            "assert payload.user_agent.app_version.primary == 2",
            "assert payload.user_agent.app_version.secondary == 3000",
            "assert payload.user_agent.app_version.tertiary == 1054751086",
            "assert payload.user_agent.mcc == \"000\"",
            "assert payload.user_agent.mnc == \"000\"",
            "assert payload.user_agent.os_version == \"0.1.0\"",
            "assert payload.user_agent.os_build_number == \"0.1.0\"",
            "assert payload.user_agent.phone_id.is_none()",
            "let web_info = match payload.web_info "
            "{ Option.Some(w) => w, Option.None => "
            f"{P}.WebInfoModel {{ web_sub_platform: 99 }} }}",
            "assert web_info.web_sub_platform == 0",
            "assert payload.connect_type == 1",
            "assert payload.connect_reason == 1",
            "assert payload.device_pairing_data.is_none()",
            f"let native = {P}.build_base_client_payload("
            f"{P}.wa_web_version(), {P}.client_profile_android(\"13\"))",
            "assert native.web_info.is_none()",
            "assert native.user_agent.platform == 0",
            f"let profile = {P}.client_profile_web()",
            "profile.phone_id = Option.Some(\"phone-1\")",
            "profile.locale_language = \"pt\"",
            "profile.locale_country = \"BR\"",
            f"let localized = {P}.build_base_client_payload("
            f"{P}.wa_web_version(), profile)",
            "assert fx_opt_str(localized.user_agent.phone_id) == \"phone-1\"",
            "assert localized.user_agent.locale_language == \"pt\"",
            "assert localized.user_agent.locale_country == \"BR\"",
        ]
    if kind == "10e.payload_login":
        return [
            f"let device = fx_device()",
            f"let payload = {P}.login_client_payload(device, "
            f"{P}.client_profile_web(), "
            f"{jid('15550000001:33@s.whatsapp.net')})",
            "assert payload.username == Option.Some(15550000001)",
            "assert payload.device == Option.Some(33)",
            "assert payload.passive == Option.Some(false)",
            "assert payload.pull == Option.Some(true)",
            "assert payload.lc == Option.Some(0)",
            "assert payload.lid_db_migrated == Option.Some(false)",
            "assert payload.device_pairing_data.is_none()",
            "assert payload.push_name.is_none()",
            "assert payload.web_info.is_some()",
            f"let passive_profile = {P}.client_profile_android(\"13\")",
            "passive_profile.passive_login = true",
            f"let device2 = fx_device()",
            "device2.login_counter = 7",
            f"let payload2 = {P}.login_client_payload(device2, "
            f"passive_profile, {jid('15550000001@s.whatsapp.net')})",
            "assert payload2.passive == Option.Some(true)",
            "assert payload2.lc == Option.Some(7)",
            "assert payload2.device == Option.Some(0)",
            "assert payload2.web_info.is_none()",
            f"let odd = {P}.login_client_payload(device, "
            f"{P}.client_profile_web(), {jid('abc@s.whatsapp.net')})",
            "assert odd.username.is_none()",
        ]
    if kind == "10e.payload_registration":
        return [
            f"let device = fx_device()",
            f"let payload = {P}.registration_client_payload(device, "
            f"{P}.client_profile_web())",
            "assert payload.username.is_none()",
            "assert payload.device.is_none()",
            "assert payload.passive == Option.Some(false)",
            "assert payload.pull == Option.Some(false)",
            "assert payload.lc.is_none()",
            "assert payload.lid_db_migrated.is_none()",
            "assert payload.push_name.is_none()",
            "let pairing = match payload.device_pairing_data "
            "{ Option.Some(d) => d, Option.None => "
            f"{P}.companion_registration_data(device, fx_fill32(0)[0..16], []) }}",
            f"assert fx_vec_hex(pairing.build_hash) == "
            f"{q(fx['build_hash_hex'])}",
            f"assert fx_vec_hex(pairing.device_props) == "
            f"{q(fx['device_props_hex'])}",
            "assert fx_vec_hex(pairing.e_regid) == \"00067932\"",
            "assert fx_vec_hex(pairing.e_keytype) == \"05\"",
            f"let named = fx_device()",
            "named.push_name = \"Ada\"",
            f"let payload2 = {P}.registration_client_payload(named, "
            f"{P}.client_profile_web())",
            "assert fx_opt_str(payload2.push_name) == \"Ada\"",
            f"let overridden = fx_device()",
            f"overridden.device_props = {P}.apply_device_props_override("
            f"overridden.device_props, "
            f"{P}.DevicePropsOverride.with_os("
            f"{P}.device_props_override_new(), \"linux\"))",
            f"let payload3 = {P}.registration_client_payload(overridden, "
            f"{P}.client_profile_web())",
            "let pairing3 = match payload3.device_pairing_data "
            "{ Option.Some(d) => d, Option.None => pairing }",
            f"assert fx_vec_hex(pairing3.device_props) != "
            f"{q(fx['device_props_hex'])}",
        ]
    if kind == "10e.payload_choice":
        return [
            f"let device = fx_device()",
            f"let payload = {P}.client_payload_for_device(device, "
            f"{P}.client_profile_web())",
            "assert payload.device_pairing_data.is_some()",
            f"let registered = {P}.apply_command_to_device_at(device, "
            f"{P}.DeviceCommand.SetId(Option.Some("
            f"{jid('15550000001:33@s.whatsapp.net')})), 5000)",
            f"let payload2 = {P}.client_payload_for_device(registered, "
            f"{P}.client_profile_web())",
            "assert payload2.device_pairing_data.is_none()",
            "assert payload2.username == Option.Some(15550000001)",
            "assert payload2.pull == Option.Some(true)",
        ]
    if kind == "10e.md5":
        text, expect = fx["md5"][case]
        return [f"assert fx_to_hex({P}.md5_digest("
                f"std.bytes.of_str({q(text)}))) == {q(expect)}"]
    if kind == "10e.props_encode":
        return [
            f"assert fx_vec_hex({P}.device_props_encode("
            f"{P}.default_device_props())) == {q(fx['device_props_hex'])}",
            f"let props = {P}.DeviceProps {{ os: Option.Some(\"linux\"), "
            f"version: Option.Some({P}.app_version(1, 2, 3)), "
            f"platform_type: Option.Some(21), "
            f"require_full_sync: Option.Some(true), "
            f"history_sync_config: Option.Some("
            f"{P}.default_history_sync_config()) }}",
            f"assert fx_vec_hex({P}.device_props_encode(props)) == "
            f"{q(fx['device_props_override_hex'])}",
            f"let empty = {P}.DeviceProps {{ os: Option.None, "
            f"version: Option.None, platform_type: Option.None, "
            f"require_full_sync: Option.None, "
            f"history_sync_config: Option.None }}",
            f"assert fx_vec_hex({P}.device_props_encode(empty)) == "
            f"{q(fx['device_props_empty_hex'])}",
        ]
    if kind == "10e.payload_encode":
        return [
            f"let device = fx_device()",
            f"assert fx_vec_hex({P}.client_payload_encode("
            f"{P}.login_client_payload(device, {P}.client_profile_web(), "
            f"{jid('15550000001:33@s.whatsapp.net')}))) == "
            f"{q(fx['login_hex'])}",
            f"assert fx_vec_hex({P}.client_payload_encode("
            f"{P}.registration_client_payload(device, "
            f"{P}.client_profile_web()))) == {q(fx['registration_hex'])}",
            f"let device2 = fx_device()",
            "device2.login_counter = 7",
            f"let profile = {P}.client_profile_android(\"13\")",
            "profile.passive_login = true",
            f"assert fx_vec_hex({P}.client_payload_encode("
            f"{P}.login_client_payload(device2, profile, "
            f"{jid('15550000001@s.whatsapp.net')}))) == "
            f"{q(fx['android_login_hex'])}",
        ]
    if kind == "10e.username":
        text, expect = fx["username_parse"][case]
        if expect is None:
            return [f"assert {P}.login_username_parse({q(text)}).is_none()"]
        return [f"assert {P}.login_username_parse({q(text)}) == "
                f"Option.Some({expect})"]
    if kind == "invariant.10e.classify_wrapped":
        lines = []
        for name in fx["classified_wrappers"]:
            desc = {"fields": [], "wrappers": [[name, {
                "fields": ["image_message"], "wrappers": []}]]}
            lines += proto_lines(desc, lambda v: [
                f"assert {P}.stanza_type_from_message({v}) == \"media\""])
        return lines
    if kind == "invariant.10e.ab_delta_keeps":
        prop = ab_prop("custom", 100, "Bool", "Bool", False)
        return [
            f"let state = {P}.ab_watch({P}.ab_props_new(), {prop})",
            f"let state = {P}.ab_apply_props(state, false, [(100, \"1\")])",
            f"let state = {P}.ab_apply_props(state, true, [])",
            f"assert fx_opt_str({P}.ab_get(state, {prop})) == \"1\"",
            f"let state = {P}.ab_apply_props(state, true, [(300, \"x\")])",
            f"assert fx_opt_str({P}.ab_get(state, {prop})) == \"1\"",
        ]
    if kind == "invariant.10e.payload_deterministic":
        return [
            f"let device = fx_device()",
            f"let first = {P}.client_payload_encode("
            f"{P}.registration_client_payload(device, "
            f"{P}.client_profile_web()))",
            f"let second = {P}.client_payload_encode("
            f"{P}.registration_client_payload(device, "
            f"{P}.client_profile_web()))",
            "assert fx_vec_hex(first) == fx_vec_hex(second)",
            "assert first.len() > 0",
        ]
    raise ValueError(f"unknown 10e check kind {kind}")
