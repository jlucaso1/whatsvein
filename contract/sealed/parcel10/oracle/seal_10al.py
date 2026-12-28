#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10al fixtures and checks, then reseal.

Provenance: Signal engine rules transcribed from the
whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/libsignal X3DH, Double Ratchet, Sender Keys,
engine wire messages) as sealed standalone in parcel 3,
restated for parcel 10 behind the SignalCipher service.
The oracle was read, not executed. The responder wire
vector below is computed here independently of the
candidate: X25519 (RFC 7748 ladder, self-checked),
HKDF/HMAC-SHA-256, AES-256-CBC (FIPS 197 self-checked),
and the engine protobuf framing. Append-only after
P10-4918 and idempotent (10al checks are stripped and
re-added).
"""

from __future__ import annotations

import hashlib
import hmac as hmac_mod
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__",
             ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"

PEER = "5511999999999:2@s.whatsapp.net"
OWN = "5511000000000:4@s.whatsapp.net"

CASES = [
    "responder x3dh whisper wire vector",
    "bundle pkmsg whisper ratchet turns consumed prekey",
    "out of order skipped keys duplicate refused",
    "tamper bad mac state unchanged",
    "identity replacement refused session kept",
    "no session and bad signed signature refusals",
    "kyber bundle strips to classic",
    "sender key group round trip redelivery no rewind",
    "sender key tamper and unknown name refusals",
    "fake peer ping pong over noise real signal",
    "prekey redelivery duplicate consumed once",
    "prekey identity mismatch and whisper no session",
    "sender distribution deterministic fields",
    "signal message wire round trip version refusal",
    "prekey message wire round trip fields",
    "reservation gate blocks then waive encrypts",
]


P=2**255-19
def x25519(scalar_bytes, u_bytes):
    k=bytearray(scalar_bytes); k[0]&=248; k[31]=(k[31]&127)|64
    n=int.from_bytes(k,'little')
    u=int.from_bytes(u_bytes,'little') & (2**255-1)
    x1,x2,z2,x3,z3,swap=u,1,0,u,1,0
    a24=121665
    for t in range(254,-1,-1):
        kt=(n>>t)&1; swap^=kt
        if swap: x2,x3=x3,x2; z2,z3=z3,z2
        swap=kt
        A=(x2+z2)%P; AA=A*A%P; B=(x2-z2)%P; BB=B*B%P; E=(AA-BB)%P
        C=(x3+z3)%P; D=(x3-z3)%P; DA=D*A%P; CB=C*B%P
        x3=(DA+CB)**2%P; z3=x1*(DA-CB)**2%P; x2=AA*BB%P; z2=E*(AA+a24*E)%P
    if swap: x2,x3=x3,x2; z2,z3=z3,z2
    return (x2*pow(z2,P-2,P)%P).to_bytes(32,'little')
def pub(secret): return x25519(secret, (9).to_bytes(32,'little'))
# RFC7748 check
a=bytes.fromhex('77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a')
assert pub(a).hex()=='8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98eaa9b4e6a'
b=bytes.fromhex('5dab087eb51dff8c3b40744e6f5f9d2a9a3d9b6b5d3a4c2b1a0987654321fedc') if False else None
def hkdf(salt,ikm,info,n):
    prk=hmac_mod.new(salt,ikm,hashlib.sha256).digest()
    okm=b''; t=b''; i=1
    while len(okm)<n:
        t=hmac_mod.new(prk,t+info+bytes([i]),hashlib.sha256).digest(); okm+=t; i+=1
    return okm[:n]
def H(key,data): return hmac_mod.new(key,data,hashlib.sha256).digest()
# AES-256 pure
SBOX=[]
def gf_mul(a,b):
    r=0
    while b:
        if b&1: r^=a
        a=((a<<1)^0x1b)&0xff if a&0x80 else a<<1; b>>=1
    return r
def gf_pow(a,e):
    r=1
    while e:
        if e&1: r=gf_mul(r,a)
        a=gf_mul(a,a); e>>=1
    return r
for i in range(256):
    inv=0 if i==0 else gf_pow(i,254)
    s=inv
    for sh in (1,2,3,4): s^=((inv<<sh)|(inv>>(8-sh)))&0xff
    SBOX.append((s^0x63)&0xff)
RCON=[1,2,4,8,16,32,64,128,27,54,108,216,171,77]
def aes_key_expand(key):
    w=[list(key[i:i+4]) for i in range(0,32,4)]
    for i in range(8,60):
        t=list(w[i-1])
        if i%8==0:
            t=[SBOX[t[1]]^RCON[i//8-1],SBOX[t[2]],SBOX[t[3]],SBOX[t[0]]]
        elif i%8==4:
            t=[SBOX[x] for x in t]
        w.append([w[i-8][j]^t[j] for j in range(4)])
    return w
def aes_block(key,block):
    w=aes_key_expand(key)
    s=[[block[r+4*c] for c in range(4)] for r in range(4)]
    def addr(rnd):
        for c in range(4):
            for r in range(4): s[r][c]^=w[rnd*4+c][r]
    addr(0)
    for rnd in range(1,15):
        for r in range(4):
            for c in range(4): s[r][c]=SBOX[s[r][c]]
        for r in range(4): s[r]=s[r][r:]+s[r][:r]
        if rnd<14:
            for c in range(4):
                a=[s[r][c] for r in range(4)]
                s[0][c]=gf_mul(a[0],2)^gf_mul(a[1],3)^a[2]^a[3]
                s[1][c]=a[0]^gf_mul(a[1],2)^gf_mul(a[2],3)^a[3]
                s[2][c]=a[0]^a[1]^gf_mul(a[2],2)^gf_mul(a[3],3)
                s[3][c]=gf_mul(a[0],3)^a[1]^a[2]^gf_mul(a[3],2)
        addr(rnd)
    return bytes(s[r][c] for c in range(4) for r in range(4))
assert aes_block(bytes(range(32)),bytes.fromhex('00112233445566778899aabbccddeeff')).hex()=='8ea2b7ca516745bfeafc49904b496089'
def aes_cbc(key,iv,pt):
    pad=16-len(pt)%16; pt=pt+bytes([pad])*pad; out=b''; prev=iv
    for i in range(0,len(pt),16):
        blk=bytes(x^y for x,y in zip(pt[i:i+16],prev)); enc=aes_block(key,blk); out+=enc; prev=enc
    return out
def varint(v):
    out=b''
    while v>=128: out+=bytes([(v&127)|128]); v>>=7
    return out+bytes([v])
def bytes_field(n,data): return varint((n<<3)|2)+varint(len(data))+data
def uint_field(n,v): return varint(n<<3)+varint(v)


def fixture():
    alice_id = bytes([0x11]) * 32
    alice_base = bytes([0x22]) * 32
    bob_id = bytes([0x33]) * 32
    bob_spk = bytes([0x44]) * 32
    bob_opk = bytes([0x55]) * 32
    pairs = [(bob_spk, pub(alice_id)),
             (bob_id, pub(alice_base)),
             (bob_spk, pub(alice_base)),
             (bob_opk, pub(alice_base))]
    transcript = b"\xff" * 32 + b"".join(
        x25519(s, p) for s, p in pairs)
    material = hkdf(bytes(32), transcript,
                    b"WhisperText", 64)
    chain = material[32:]
    seed = H(chain, b"\x01")
    keys = hkdf(bytes(32), seed, b"WhisperMessageKeys", 80)
    ciphertext = aes_cbc(keys[:32], keys[64:80], b"hello")
    unsigned = (b"\x33"
                + bytes_field(1, b"\x05" + pub(bob_spk))
                + uint_field(2, 0) + uint_field(3, 0)
                + bytes_field(4, ciphertext))
    mac = H(keys[32:64],
            b"\x05" + pub(bob_id)
            + b"\x05" + pub(alice_id) + unsigned)[:8]
    return {
        "responder_whisper_hello":
            (unsigned + mac).hex(),
        "alice_identity_public": pub(alice_id).hex(),
        "bob_signed_public": pub(bob_spk).hex(),
        "distribution_id": 0x04030201,
        "distribution_chain": (bytes([91]) * 32).hex(),
        "distribution_signing":
            pub(bytes([90]) * 32).hex(),
        "receipt_render":
            f'<receipt to="{PEER}" id="PING1"/>',
        "ack_render": (
            '<ack class="message" id="PING1" '
            f'to="{PEER}" from="{OWN}" type="text"/>'),
    }


def build_checks(fx):
    return [{"kind": "10al.body", "case": i, "desc": desc}
            for i, desc in enumerate(CASES)]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "signal_real.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10al.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10al" not in slice_name:
        slice_name = slice_name + "+10al"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks",
             "", f"{len(checks)} checks. Oracle pin "
             f"`{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json",
                              "MANIFEST.sha256"):
            continue
        entries.append({
            "path": rel.as_posix(),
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
        "\n".join(sorted(
            sha_lines,
            key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: "
          f"{len(checks)} checks ({len(new)} in 10al), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
