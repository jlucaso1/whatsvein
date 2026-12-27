#!/usr/bin/env python3
"""Sealed-check runner for parcel 9: generates one Blood harness with
exactly one test per check in checks.json, executing the candidate in
the overlay against the sealed fixtures, then runs `blood test`.
Exit 0 iff every check passes with zero skipped.

Env (set by verifier/verify.py): CONTRACT_DIR, OVERLAY_DIR, BLOOD_BIN.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from preludes import PRELUDE, PRELUDE_9B, PRELUDE_9C
from gen_9d import PRELUDE_9D, gen_check_9d
from gen_9e import PRELUDE_9E, gen_check_9e
from gen_9f import PRELUDE_9F, gen_check_9f
from gen_9g import PRELUDE_9G, gen_check_9g
from gen_9h import PRELUDE_9H, gen_check_9h
from gen_9i import PRELUDE_9I, gen_check_9i

P = "parcel9_appstate"




def _bool(v) -> str:
    return "true" if v else "false"


def _obytes(v) -> str:
    return "Option.None" if v is None else f'Option.Some(hexv("{v}"))'


def _ostr(v) -> str:
    return "Option.None" if v is None else f"Option.Some({blood_str(v)})"


def _onum(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def record_lit(j) -> str:
    return (
        f"{P}.SyncdRecord {{ index_present: {_bool(j['ip'])}, "
        f"index_blob: {_obytes(j['ib'])}, value_present: {_bool(j['vp'])}, "
        f"value_blob: {_obytes(j['vb'])}, key_id_present: {_bool(j['kp'])}, "
        f"key_id: {_obytes(j['kid'])} }}"
    )


def mutation_lit(j) -> str:
    return (
        f"{P}.SyncdMutation {{ operation: {_onum(j['op'])}, "
        f"record_present: {_bool(j['rp'])}, record: {record_lit(j['record'])} }}"
    )


def external_lit(j) -> str:
    return (
        f"{P}.ExternalBlobReference {{ media_key: {_obytes(j['mk'])}, "
        f"direct_path: {_ostr(j['dp'])}, handle: {_ostr(j['handle'])}, "
        f"file_size_bytes: {_onum(j['fsb'])}, file_sha256: {_obytes(j['sha'])}, "
        f"file_enc_sha256: {_obytes(j['enc'])} }}"
    )


def patch_lit(j) -> str:
    muts = ", ".join(mutation_lit(m) for m in j["muts"])
    return (
        f"{P}.SyncdPatch {{ version_present: {_bool(j['vp'])}, version: {_onum(j['v'])}, "
        f"mutations: [{muts}], external_present: {_bool(j['ep'])}, "
        f"external: {external_lit(j['ext'])}, snapshot_mac: {_obytes(j['smac'])}, "
        f"patch_mac: {_obytes(j['pmac'])}, key_id_present: {_bool(j['kp'])}, "
        f"key_id: {_obytes(j['kid'])}, exit_code_present: {_bool(j['exit'])}, "
        f"device_index: {_onum(j['dev'])}, client_debug_data: {_obytes(j['debug'])} }}"
    )


def snapshot_lit(j) -> str:
    recs = ", ".join(record_lit(r) for r in j["records"])
    return (
        f"{P}.SyncdSnapshot {{ version_present: {_bool(j['vp'])}, version: {_onum(j['v'])}, "
        f"records: [{recs}], mac: {_obytes(j['mac'])}, "
        f"key_id_present: {_bool(j['kp'])}, key_id: {_obytes(j['kid'])} }}"
    )


def debug_lit(j) -> str:
    primary = "Option.None" if j["primary"] is None else f"Option.Some({_bool(j['primary'])})"
    return (
        f"{P}.PatchDebugData {{ current_lthash: {_obytes(j['cur'])}, "
        f"new_lthash: {_obytes(j['new'])}, patch_version: {_obytes(j['pv'])}, "
        f"collection_name: {_obytes(j['coll'])}, "
        f"first_four_bytes_from_a_hash_of_snapshot_mac_key: {_obytes(j['first4'])}, "
        f"new_lthash_subtract: {_obytes(j['sub'])}, number_add: {_onum(j['add'])}, "
        f"number_remove: {_onum(j['remove'])}, number_override: {_onum(j['over'])}, "
        f"sender_platform: {_onum(j['platform'])}, is_sender_primary: {primary} }}"
    )


def action_lit(j) -> str:
    return (
        f"{P}.SyncActionData {{ index: {_obytes(j['index'])}, "
        f"value_present: {_bool(j['vp'])}, value_bytes: {_obytes(j['vb'])}, "
        f"timestamp: {_onum(j['ts'])}, padding: {_obytes(j['pad'])}, "
        f"version: {_onum(j['ver'])} }}"
    )


def _try_ok(expr: str, ok: str = '"ok"') -> str:
    return (
        f"let out = try {{\n        {expr}\n        {ok}\n    }} catch {{\n"
        f"        e => verr_proj(e)\n    }}\n    assert out == EXPECT"
    )


def gen_check_9b(case: dict, expect: str) -> str | None:
    kind = case["kind"]
    inp = case["input"]
    if kind == "validate.external":
        body = _try_ok(f"{P}.validate_external_reference({blood_str(inp['coll'])}, {external_lit(inp['ext'])})?")
    elif kind == "validate.mutation":
        body = _try_ok(f"{P}.validate_mutation({blood_str(inp['coll'])}, {mutation_lit(inp['mut'])})?")
    elif kind == "validate.patch":
        body = (
            f"let out = try {{\n"
            f"        let v = {P}.validate_patch({blood_str(inp['coll'])}, {patch_lit(inp['patch'])})?\n"
            f"        let dbg = match v.debug_data.clone() {{\n"
            f"            Option.Some(d) => debug_proj(d),\n"
            f"            Option.None => \"null\",\n"
            f"        }}\n"
            f"        \"ok|external=${{bstr(v.external)}}|exit=${{bstr(v.exit_code_present)}}|debug=${{dbg}}\"\n"
            f"    }} catch {{\n        e => verr_proj(e)\n    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind == "validate.snapshot":
        body = _try_ok(f"{P}.validate_snapshot({blood_str(inp['coll'])}, {snapshot_lit(inp['snap'])})?")
    elif kind == "validate.set":
        items = ", ".join(
            f"{P}.SetMutationInput {{ index: {blood_str(i['index'])}, version: {i['version']}, "
            f"key_id: hexv(\"{i['kid']}\"), index_mac: hexv(\"{i['imac']}\"), "
            f"value_mac: hexv(\"{i['vmac']}\"), collection: {blood_str(i['coll'])}, "
            f"binary_sync_data: hexv(\"{i['data']}\") }}"
            for i in inp["inputs"]
        )
        body = (
            f"let inputs: Vec<{P}.SetMutationInput> = [{items}]\n"
            f"    let out = try {{\n"
            f"        let ts = {P}.validate_set_mutations({blood_str(inp['coll'])}, inputs)?\n"
            f"        let joined = \"\"\n"
            f"        let first = true\n"
            f"        for t in ts {{\n"
            f"            if !first {{ joined.push(\",\") }}\n"
            f"            first = false\n"
            f"            joined.push(\"${{t}}\")\n"
            f"        }}\n"
            f"        \"ok|${{joined}}\"\n"
            f"    }} catch {{\n        e => verr_proj(e)\n    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind == "validate.dup_version":
        versions = ", ".join(str(v) for v in inp["versions"])
        body = (
            f"let versions: Vec<u64> = [{versions}]\n    "
            + _try_ok(f"{P}.validate_no_duplicate_patch_version(versions)?")
        )
    elif kind == "validate.same_index":
        muts = ", ".join(
            f"{P}.BatchMutation {{ index: {blood_str(m['index'])}, operation: {m['op']}, "
            f"binary_sync_data: [], key_id: [] }}"
            for m in inp["muts"]
        )
        if inp["kind"].startswith("other:"):
            kind_lit = f"{P}.SyncDataType.Other({blood_str(inp['kind'][6:])})"
        else:
            kind_lit = f"{P}.SyncDataType.{inp['kind'].capitalize()}"
        layer = "FailingInspect" if inp["inspect_fail"] else "Recording"
        body = (
            f"let muts: Vec<{P}.BatchMutation> = [{muts}]\n"
            f"    let cell = {P}.batch_diagnostics_cell()\n"
            f"    let result = provide {{ {P}.BatchDiagnostics.{layer}(cell.share()) }} {{\n"
            f"        try {{\n"
            f"            {P}.validate_no_same_index(muts, {kind_lit})?\n"
            f"            \"ok\"\n"
            f"        }} catch {{\n            e => verr_proj(e)\n        }}\n"
            f"    }}\n"
            f"    let events = cell.with_mutex {{ mut e => e.clone() }}\n"
            f"    std.sync.Shared.release_mutex(move cell)\n"
            f"    let joined = \"\"\n"
            f"    let first = true\n"
            f"    for ev in events {{\n"
            f"        if !first {{ joined.push(\";\") }}\n"
            f"        first = false\n"
            f"        joined.push(ev.clone())\n"
            f"    }}\n"
            f"    assert \"${{result}}|${{joined}}\" == EXPECT"
        )
    elif kind.startswith("proto.decode_"):
        what = kind[len("proto.decode_"):]
        proj = {
            "patch": "patch_proj",
            "snapshot": "snapshot_proj",
            "external": "external_proj",
            "debug": "debug_proj",
            "record": "record_proj",
            "mutation": "mutation_proj",
        }.get(what)
        if what == "action":
            ok = (
                '"ok|${obytes(a.index.clone())}|${bstr(a.value_present)}|'
                '${obytes(a.value_bytes.clone())}|${oi64(a.timestamp)}|'
                '${obytes(a.padding.clone())}|${oi32(a.version)}"'
            )
        else:
            ok = f'"ok|${{{proj}(a)}}"'
        body = (
            f"let out = try {{\n"
            f"        let a = {P}.decode_{ {'patch':'syncd_patch','snapshot':'syncd_snapshot','external':'external_blob_reference','debug':'patch_debug_data','action':'sync_action_data','record':'syncd_record','mutation':'syncd_mutation'}[what] }(hexv(\"{inp}\"))?\n"
            f"        {ok}\n"
            f"    }} catch {{\n        e => \"err|${{e.message()}}\"\n    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind.startswith("proto.encode_"):
        what = kind[len("proto.encode_"):]
        lit = {
            "patch": patch_lit,
            "snapshot": snapshot_lit,
            "external": external_lit,
            "debug": debug_lit,
            "record": record_lit,
            "mutation": mutation_lit,
            "action": action_lit,
        }[what](inp)
        fn = {
            "patch": "encode_syncd_patch",
            "snapshot": "encode_syncd_snapshot",
            "external": "encode_external_blob_reference",
            "debug": "encode_patch_debug_data",
            "record": "encode_syncd_record",
            "mutation": "encode_syncd_mutation",
            "action": "encode_sync_action_data",
        }[what]
        body = (
            f"let out = try {{\n"
            f"        hex_of({P}.{fn}({lit})?)\n"
            f"    }} catch {{\n        e => \"err|${{e.message()}}\"\n    }}\n"
            f"    assert out == EXPECT"
        )
    else:
        return None
    return body.replace("EXPECT", expect)



def state_lit(j) -> str:
    return (
        f"{P}.HashState {{ version: {j['version']}, hash: hexv(\"{j['hash']}\"), "
        f"mac_mismatch_fatal: {_bool(j['fatal'])}, bootstrapped: {_bool(j['boot'])} }}"
    )


def keys_lit(entries) -> str:
    items = ", ".join(
        f"{P}.KeyEntry {{ key_id: hexv(\"{e['kid']}\"), master_key: hexv(\"{e['master']}\") }}"
        for e in entries
    )
    return f"[{items}]"


def node_lit(j) -> str:
    attrs = ", ".join(
        f"{P}.Attr {{ key: {blood_str(k)}, value: {blood_str(v)} }}" for k, v in j["attrs"]
    )
    content = j["content"]
    if content is None:
        content_lit = f"{P}.NodeContent.Empty"
    elif "bytes" in content:
        content_lit = f"{P}.NodeContent.Bytes(hexv(\"{content['bytes']}\"))"
    elif "str" in content:
        content_lit = f"{P}.NodeContent.String({blood_str(content['str'])})"
    else:
        children = ", ".join(node_lit(n) for n in content["nodes"])
        content_lit = f"{P}.NodeContent.Nodes([{children}])"
    return (
        f"{P}.Node {{ tag: {blood_str(j['tag'])}, attrs: [{attrs}], "
        f"content: {content_lit} }}"
    )


def gen_check_9c(case: dict, expect: str) -> str | None:
    kind = case["kind"]
    inp = case["input"]
    if kind == "process.patch":
        prev = ", ".join(
            f"{P}.PrevEntry {{ index_mac: hexv(\"{e['imac']}\"), "
            f"value_mac: hexv(\"{e['vmac']}\") }}"
            for e in inp["prev"]
        )
        prev_layer = (
            f"{P}.PrevValueMacs.Failing"
            if inp["prev_fail"]
            else f"{P}.PrevValueMacs.Fixed([{prev}])"
        )
        body = (
            f"let entries: Vec<{P}.KeyEntry> = {keys_lit(inp['keys'])}\n"
            f"    let out = provide {{ {P}.AppStateKeys.Fixed(entries), {prev_layer} }} {{\n"
            f"        try {{\n"
            f"            let r = {P}.process_patch({patch_lit(inp['patch'])}, "
            f"{state_lit(inp['state'])}, {_bool(inp['validate'])}, {blood_str(inp['coll'])})?\n"
            f"            let removed = \"\"\n"
            f"            let first = true\n"
            f"            for b in r.removed_index_macs.clone() {{\n"
            f"                if !first {{ removed.push(\";\") }}\n"
            f"                first = false\n"
            f"                removed.push(hex_of(b.clone()))\n"
            f"            }}\n"
            f"            \"ok|${{state_proj(r.state.clone())}}|[${{mutations_proj(r.mutations.clone())}}]|[${{macs_proj(r.added_macs.clone())}}]|[${{removed}}]\"\n"
            f"        }} catch {{\n            e => aerr_proj(e)\n        }}\n"
            f"    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind == "process.snapshot":
        body = (
            f"let entries: Vec<{P}.KeyEntry> = {keys_lit(inp['keys'])}\n"
            f"    let out = provide {{ {P}.AppStateKeys.Fixed(entries) }} {{\n"
            f"        try {{\n"
            f"            let r = {P}.process_snapshot({snapshot_lit(inp['snap'])}, "
            f"{state_lit(inp['state'])}, {_bool(inp['validate'])}, {blood_str(inp['coll'])})?\n"
            f"            \"ok|${{state_proj(r.state.clone())}}|[${{mutations_proj(r.mutations.clone())}}]|[${{macs_proj(r.mutation_macs.clone())}}]\"\n"
            f"        }} catch {{\n            e => aerr_proj(e)\n        }}\n"
            f"    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind == "collect.key_ids":
        snap = (
            "Option.None"
            if inp["snap"] is None
            else f"Option.Some({snapshot_lit(inp['snap'])})"
        )
        patches = ", ".join(patch_lit(p) for p in inp["patches"])
        body = (
            f"let patches: Vec<{P}.SyncdPatch> = [{patches}]\n"
            f"    let ids = {P}.collect_key_ids({snap}, patches)\n"
            f"    let out = \"\"\n"
            f"    let first = true\n"
            f"    for id in ids {{\n"
            f"        if !first {{ out.push(\",\") }}\n"
            f"        first = false\n"
            f"        out.push(hex_of(id.clone()))\n"
            f"    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind == "process.summary":
        muts = ", ".join(
            f"{P}.DecodedMutation {{ operation: {m['op']}, "
            f"index: [{', '.join(blood_str(p) for p in m['index'])}], "
            f"index_bytes: Option.None, value_present: false, value_bytes: Option.None, "
            f"timestamp: Option.None, padding: Option.None, version: Option.None, "
            f"index_mac: [], value_mac: [] }}"
            for m in inp["muts"]
        )
        body = (
            f"let muts: Vec<{P}.DecodedMutation> = [{muts}]\n"
            f"    assert {P}.mutation_summary(muts) == EXPECT"
        )
    elif kind in ("node.parse_list", "node.parse_sync_list"):
        fn = "parse_patch_list" if kind == "node.parse_list" else "parse_sync_patch_list"
        ok = (
            '"ok|${patch_list_proj(r)}"'
            if kind == "node.parse_list"
            else '"ok|${patch_list_proj(r.list.clone())}|${ou64(r.version)}"'
        )
        body = (
            f"let out = try {{\n"
            f"        let r = {P}.{fn}({node_lit(inp)})?\n"
            f"        {ok}\n"
            f"    }} catch {{\n        e => pderr_proj(e)\n    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind in ("node.parse_lists", "node.parse_sync_lists"):
        fn = "parse_patch_lists" if kind == "node.parse_lists" else "parse_sync_patch_lists"
        item = (
            "patch_list_proj(item.clone())"
            if kind == "node.parse_lists"
            else '"${patch_list_proj(item.list.clone())}|${ou64(item.version)}"'
        )
        body = (
            f"let out = try {{\n"
            f"        let lists = {P}.{fn}({node_lit(inp)})?\n"
            f"        let joined = \"\"\n"
            f"        let first = true\n"
            f"        for item in lists {{\n"
            f"            if !first {{ joined.push(\";\") }}\n"
            f"            first = false\n"
            f"            joined.push({item})\n"
            f"        }}\n"
            f"        \"ok|[${{joined}}]\"\n"
            f"    }} catch {{\n        e => pderr_proj(e)\n    }}\n"
            f"    assert out == EXPECT"
        )
    elif kind == "crypto.expand":
        body = (
            f"let k = {P}.expand_app_state_keys(hexv(\"{inp['master']}\"))\n"
            f"    assert \"${{hex_of(k.index.clone())}}|${{hex_of(k.value_encryption.clone())}}|"
            f"${{hex_of(k.value_mac.clone())}}|${{hex_of(k.snapshot_mac.clone())}}|"
            f"${{hex_of(k.patch_mac.clone())}}\" == EXPECT"
        )
    elif kind == "crypto.index_mac":
        body = (
            f"assert hex_of({P}.generate_index_mac(hexv(\"{inp['index']}\"), "
            f"hexv(\"{inp['key']}\"))) == EXPECT"
        )
    elif kind == "crypto.content_mac":
        body = (
            f"assert hex_of({P}.generate_content_mac({inp['op']}, hexv(\"{inp['data']}\"), "
            f"hexv(\"{inp['kid']}\"), hexv(\"{inp['key']}\"))) == EXPECT"
        )
    elif kind == "crypto.patch_mac":
        body = (
            f"assert hex_of({P}.generate_patch_mac_for_patch({patch_lit(inp['patch'])}, "
            f"{blood_str(inp['name'])}, hexv(\"{inp['key']}\"), {inp['version']})) == EXPECT"
        )
    elif kind == "crypto.snapshot_mac":
        body = (
            f"assert hex_of({P}.generate_snapshot_mac({inp['version']}, "
            f"hexv(\"{inp['hash']}\"), {blood_str(inp['name'])}, "
            f"hexv(\"{inp['key']}\"))) == EXPECT"
        )
    elif kind == "crypto.lthash":
        subtract = ", ".join(f"hexv(\"{h}\")" for h in inp["subtract"])
        add = ", ".join(f"hexv(\"{h}\")" for h in inp["add"])
        body = (
            f"let subtract: Vec<Vec<u8>> = [{subtract}]\n"
            f"    let add: Vec<Vec<u8>> = [{add}]\n"
            f"    assert hex_of({P}.lthash_apply(hexv(\"{inp['base']}\"), subtract, add)) == EXPECT"
        )
    elif kind == "crypto.value_tail":
        body = f"assert hex_of({P}.value_mac_tail(hexv(\"{inp['blob']}\"))) == EXPECT"
    elif kind == "crypto.has_baseline":
        body = f"assert bstr({state_lit(inp['state'])}.has_baseline()) == EXPECT"
    elif kind == "record.encode":
        body = (
            f"let keys = {P}.expand_app_state_keys(hexv(\"{inp['master']}\"))\n"
            f"    let out = {P}.encode_record({inp['op']}, hexv(\"{inp['index']}\"), "
            f"hexv(\"{inp['value']}\"), {inp['version']}, keys, hexv(\"{inp['kid']}\"), "
            f"hexv(\"{inp['iv']}\"))\n"
            f"    assert \"${{hex_of(out.record.index_mac.clone())}}|"
            f"${{hex_of(out.record.value_blob.clone())}}|${{hex_of(out.value_mac.clone())}}\" == EXPECT"
        )
    elif kind == "record.decode":
        body = (
            f"let keys = {P}.expand_app_state_keys(hexv(\"{inp['master']}\"))\n"
            f"    let out = try {{\n"
            f"        let m = {P}.decode_record({inp['op']}, {record_lit(inp['record'])}, "
            f"keys, hexv(\"{inp['kid']}\"), {_bool(inp['validate'])})?\n"
            f"        \"ok|${{decoded_proj(m.clone())}}|${{hex_of(m.index_mac.clone())}}|${{hex_of(m.value_mac.clone())}}\"\n"
            f"    }} catch {{\n        e => aerr_proj(e)\n    }}\n"
            f"    assert out == EXPECT"
        )
    else:
        return None
    return body.replace("EXPECT", expect)


def blood_str(s: str) -> str:
    return f'str_of_hex("{s.encode("utf-8").hex()}")'


def gen_check(case: dict) -> list[str]:
    kind = case["kind"]
    inp = case["input"]
    expect = blood_str(case["expect"])
    if kind == "schema.entry":
        body = f"assert opt_schema_proj({P}.schema_by_name({blood_str(inp)})) == {expect}"
    elif kind == "schema.wire_entry":
        body = f"assert opt_schema_proj({P}.schema_by_wire_name({blood_str(inp)})) == {expect}"
    elif kind == "schema.all":
        body = (
            f"let all = {P}.all_schemas()\n"
            f"    let keys = \"\"\n"
            f"    let first = true\n"
            f"    for s in all {{\n        if !first {{ keys.push(\",\") }}\n        first = false\n        keys.push(s.key.clone())\n    }}\n"
            f"    assert \"${{all.len()}}:${{keys}}\" == {expect}"
        )
    elif kind == "schema.collections":
        body = (
            f"let out = \"\"\n"
            f"    let first = true\n"
            f"    for c in {P}.collections() {{\n        if !first {{ out.push(\",\") }}\n        first = false\n        out.push(c.wire())\n    }}\n"
            f"    assert out == {expect}"
        )
    elif kind == "schema.patch_name":
        body = (
            f"let p = {P}.patch_name_from_wire({blood_str(inp)})\n"
            f"    assert \"${{p.wire()}}:${{p.reservation_rank()}}\" == {expect}"
        )
    elif kind == "schema.label_message":
        body = (
            f"let lm = {P}.label_message_schema()\n"
            f"    let in_all = false\n"
            f"    for s in {P}.all_schemas() {{\n        if s.name == lm.name {{ in_all = true }}\n    }}\n"
            f"    assert \"${{schema_proj(lm)}}|in_all=${{bstr(in_all)}}\" == {expect}"
        )
    elif kind == "schema.known_command":
        body = f"assert bstr({P}.is_known_app_state_command({blood_str(inp)})) == {expect}"
    elif kind == "schema.sanitize":
        body = f"assert {P}.sanitize_command({blood_str(inp)}) == {expect}"
    elif kind == "schema.new":
        body = (
            f"let s = {P}.schema_new(\"Custom\", \"custom\", \"Host\", {P}.Collection.Regular, 1, "
            f"{P}.Scope.Account, [{P}.IndexPart.Literal {{ value: \"custom\" }}])\n"
            f"    assert schema_proj(s) == {expect}"
        )
    else:
        body = gen_check_9b(case, expect)
        if body is None:
            body = gen_check_9c(case, expect)
        if body is None:
            body = gen_check_9d(case, expect)
        if body is None:
            body = gen_check_9e(case, expect)
        if body is None:
            body = gen_check_9f(case, expect)
        if body is None:
            body = gen_check_9g(case, expect)
        if body is None:
            body = gen_check_9h(case, expect)
        if body is None:
            body = gen_check_9i(case, expect)
        if body is None:
            raise ValueError(f"unknown kind {kind}")
    return body.split("\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default=None)
    ap.add_argument("--generate-only", action="store_true")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    contract = Path(os.environ.get("CONTRACT_DIR", here.parent)).resolve()
    overlay = Path(os.environ.get("OVERLAY_DIR", Path.cwd())).resolve()
    blood = os.environ.get("BLOOD_BIN")
    if not blood:
        for candidate in (contract.parents[2] / "tools/blood-0.0.22/blood",
                          Path.cwd() / "tools/blood-0.0.22/blood",
                          Path.home() / "workspace/whatsvein-work/tools/blood-0.0.22/blood"):
            if candidate.is_file():
                blood = str(candidate)
                break
    checks = json.loads((contract / "checks.json").read_text())["checks"]
    fixtures = {}
    for path in sorted((contract / "fixtures").glob("*.json")):
        fixtures[path.stem] = json.loads(path.read_text())["cases"]
    if args.only:
        wanted = set(args.only.split(","))
        checks = [c for c in checks if c["id"] in wanted]
        if len(checks) != len(wanted):
            print(f"unknown check ids: {wanted - {c['id'] for c in checks}}", file=sys.stderr)
            return 2
    lines = [PRELUDE + PRELUDE_9B + PRELUDE_9C + PRELUDE_9D + PRELUDE_9E + PRELUDE_9F + PRELUDE_9G + PRELUDE_9H + PRELUDE_9I]
    for check in checks:
        case = fixtures[check["fixture"]][check["index"]]
        assert case["kind"] == check["kind"]
        label = f"{check['id']} {check['kind']}"
        lines.append(f'test "{label}" {{')
        lines += ["    " + line for line in gen_check(case)]
        lines.append("}")
        lines.append("")
    harness_dir = overlay / "sealed_checks_gen"
    harness_dir.mkdir(parents=True, exist_ok=True)
    harness = harness_dir / "harness.blood"
    harness.write_text("\n".join(lines), encoding="utf-8")
    print(f"generated {harness} with {len(checks)} checks")
    if args.generate_only:
        return 0
    if not blood:
        print("blood binary not found (set BLOOD_BIN)", file=sys.stderr)
        return 2
    env = dict(os.environ, BLOOD_NO_VERDICT_CACHE="1", NO_COLOR="1")
    proc = subprocess.run([blood, "test", "sealed_checks_gen/harness.blood"],
                          cwd=overlay, env=env, capture_output=True, text=True)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    m = re.search(r"passed=(\d+) failed=(\d+) skipped=(\d+) refused=(\d+)",
                  proc.stdout + proc.stderr)
    if not m:
        print("CHECKS FAIL: no blood test summary", file=sys.stderr)
        return 1
    passed, failed, skipped, refused = (int(g) for g in m.groups())
    print(f"CHECKS passed={passed} failed={failed} skipped={skipped} "
          f"refused={refused} total={len(checks)}")
    ok = (proc.returncode == 0 and passed == len(checks)
          and failed == 0 and skipped == 0 and refused == 0)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
