#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11c.

Generates Blood harnesses with one test per check in the
sealed fixture, executing the candidate in the verifier
overlay, then runs `blood test` on each chunk.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11c

priv fn join_strs(items: Vec<str>) -> str {{
    let out = ""
    for i in 0..items.len() {{
        if i > 0 {{
            out = "${{out}},"
        }}
        out = "${{out}}${{items[i]}}"
    }}
    out
}}

priv fn opt_u64(v: Option<u64>) -> str {{
    match v {{
        Option.Some(n) => "${{n}}",
        Option.None => "None",
    }}
}}

priv fn opt_str(v: Option<str>) -> str {{
    match v {{
        Option.Some(s) => s.clone(),
        Option.None => "None",
    }}
}}

priv fn blob_str(blob: Vec<u64>) -> str {{
    let parts: Vec<str> = []
    for byte in blob {{
        parts.push("${{byte}}")
    }}
    join_strs(parts)
}}

priv fn fmt_str(f: {P}.AudioFormat) -> str {{
    "${{{P}.audio_codec_code(f.codec)}}/${{{P}.audio_rtp_profile_code(f.rtp_profile)}}/${{f.signaling_rate}}/${{f.rtp_clock_rate}}/${{f.rtp_payload_type}}"
}}

priv fn snap(tx: u64, media: str, limit: u64,
             specs: Vec<str>) -> {P}.GroupSnapshot {{
    let participants: Vec<{P}.GroupParticipant> = []
    for spec in specs {{
        let fields = spec.split(";")
        let devices: Vec<{P}.GroupDevice> = []
        if fields.len() > 3 && fields[3] != "" {{
            for dev in fields[3].split(",") {{
                let pair = dev.split("=")
                let pid: Option<u64> = if pair.len() > 1 && pair[1] != "-" {{
                    {P}.parse_u64(pair[1].clone())
                }} else {{
                    Option.None
                }}
                devices.push({P}.GroupDevice {{
                    jid: pair[0].clone(), pid: pid,
                    platform: Option.None,
                    capability_version: Option.None }})
            }}
        }}
        participants.push({P}.GroupParticipant {{
            jid: fields[0].clone(),
            pn: if fields.len() > 1 && fields[1] != "-" {{
                Option.Some(fields[1].clone())
            }} else {{
                Option.None
            }},
            state: if fields.len() > 2 && fields[2] != "-" {{
                Option.Some(fields[2].clone())
            }} else {{
                Option.None
            }},
            participant_type: Option.None,
            error: Option.None, devices: devices }})
    }}
    {P}.GroupSnapshot {{
        call_id: "C1", call_creator: "1@lid",
        group_jid: Option.None, transaction_id: tx,
        media: media.clone(), connected_limit: limit,
        joinable: true, av_upgradable: false,
        rekey_requested: false, participants: participants,
        relay: Option.None }}
}}

priv fn snap_relay(s: {P}.GroupSnapshot, tx: Option<u64>)
    -> {P}.GroupSnapshot {{
    let out = s.clone()
    out.relay = Option.Some({P}.GroupRelay {{
        transaction_id: tx, key_len: 32,
        warp_mi_tag_len: Option.None, token_lens: [4],
        endpoints: [{P}.GroupRelayEndpoint {{
            token_id: 0, ipv4: Option.Some("10.0.0.1"),
            port: Option.Some(3478), is_fna: false }}] }})
    out
}}

priv fn snap_rekey(s: {P}.GroupSnapshot) -> {P}.GroupSnapshot {{
    let out = s.clone()
    out.rekey_requested = true
    out
}}

priv fn group_summary(s: {P}.GroupCallState) -> str {{
    let snap_part = match s.snapshot {{
        Option.None => "none",
        Option.Some(snap) => {{
            let ps: Vec<str> = []
            for p in snap.participants {{
                let ds: Vec<str> = []
                for d in p.devices {{
                    ds.push("${{d.jid}}=${{opt_u64(d.pid)}}")
                }}
                ps.push("${{p.jid}}:${{opt_str(p.state)}}:[${{join_strs(ds)}}]")
            }}
            let relay_tx = match snap.relay {{
                Option.None => "none",
                Option.Some(r) => opt_u64(r.transaction_id),
            }}
            "tx=${{snap.transaction_id}} media=${{snap.media}} relay=${{relay_tx}} ps=[${{join_strs(ps)}}]"
        }},
    }}
    let shares: Vec<str> = []
    for share in s.screen_shares {{
        shares.push("${{share.participant}}:${{share.state}}")
    }}
    let room = match s.waiting_room {{
        Option.None => "none",
        Option.Some(r) => "${{r.media}}:${{r.enabled}}:${{r.is_admin}}:${{opt_u64(r.transaction_id)}}",
    }}
    "${{snap_part}} hands=[${{join_strs(s.raised_hands)}}] shares=[${{join_strs(shares)}}] owed=${{s.owed_rekey}} claimed=${{opt_u64(s.rekey_claimed)}} deferred=${{opt_u64(s.deferred_rekey)}} room=${{room}}"
}}

priv fn video_summary(n: {P}.VideoNegotiation) -> str {{
    let orientations: Vec<str> = []
    for o in n.peer_orientations {{
        orientations.push("${{o.announcer}}=${{o.orientation}}@${{o.announced_at}}")
    }}
    let caps: Vec<str> = []
    for c in n.peer_capabilities {{
        caps.push("${{c.device}}=${{c.bit}}")
    }}
    "self=${{n.self_state}} peer=${{n.peer_state}} pe=${{n.peer_request_epoch}} pp=${{opt_u64(n.pending_peer_request)}} se=${{n.self_request_epoch}} sp=${{opt_u64(n.pending_self_request)}} orient=${{n.self_orientation}} peers=[${{join_strs(orientations)}}] caps=[${{join_strs(caps)}}]"
}}

priv fn pending_summary(b: {P}.PendingBuffer) -> str {{
    let items: Vec<str> = []
    for item in b.items {{
        items.push("${{item.kind}}:${{item.call_id}}:${{item.stanza_id}}@${{item.expires_at_ms}}")
    }}
    "items=[${{join_strs(items)}}] sweep=${{b.rekey_sweep_claimed}}"
}}

priv fn pending_items(items: Vec<{P}.PendingControl>) -> str {{
    let parts: Vec<str> = []
    for item in items {{
        parts.push("${{item.kind}}:${{item.call_id}}:${{item.stanza_id}}")
    }}
    join_strs(parts)
}}

priv fn mailbox_summary(m: {P}.GroupMailbox) -> str {{
    let items: Vec<str> = []
    for item in m.items {{
        items.push("${{item.kind}}:u=${{opt_u64(item.update_transaction)}}:e=${{opt_u64(item.epoch_transaction)}}")
    }}
    "items=[${{join_strs(items)}}] max=${{m.max_payload_bytes}}"
}}
"""


def b(value) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "Option.None"
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(b(v) for v in value) + "]"
    return str(value)


def gen(case) -> str:
    lines = []
    if "body" in case:
        lines.extend("    " + line for line in case["body"])
        expected = ", ".join(b(t) for t in case["transcript"])
        lines.append(f"    assert t == [{expected}]")
    else:
        lines.append(
            f"    assert {case['expr']} == {b(case['expected'])}")
    return "\n".join(lines) + "\n"


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / "whatsvein-work"
                    / "tools" / "blood-0.0.22" / "blood")
    fixture = json.loads(
        (contract / "fixtures" / "voip11c.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f'{gen(case)}}}\n')
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    chunk = 68
    total = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11c_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11c",
            f"namespace parcel11_voip.sealed11c{start // chunk}")
        body = [prelude] + parts[start:start + chunk]
        (overlay / name).write_text("\n".join(body))
        result = subprocess.run(
            [blood, "test", name], cwd=overlay, env=env,
            capture_output=True, text=True, timeout=900)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        if result.returncode != 0:
            return 1
        want = min(chunk, len(cases) - start)
        if f"passed={want}" not in result.stdout:
            print(f"expected {want} passed in {name}",
                  file=sys.stderr)
            return 1
        total += want
    print(f"sealed parcel11 11c: {total} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
