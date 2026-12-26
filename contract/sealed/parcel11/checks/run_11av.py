#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11av.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. The independent peer is OpenSSL DTLS 1.2 over
127.0.0.1: `s_server` for the client checks (started
before the harness, fed the reply line once the candidate
application data arrives) and `s_client` for the server
checks (started once the harness socket is bound, fed the
request line once its handshake output appears). OpenSSL
is a test oracle only, never a repo dependency; if it is
absent this runner fails rather than skipping. Until
integration assigns the prefix, fixture ids are
provisional (P11-11av-NN); the runner does not depend on
them.
"""
from __future__ import annotations

import json
import os
import pty
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

PRELUDE = """namespace parcel11_voip.sealed11av

priv fn hex_bytes(s: str) -> Vec<u8> {
    let out: Vec<u8> = []
    for i in 0..s.len() / 2 {
        let hi = s.byte(2 * i)
        let lo = s.byte(2 * i + 1)
        let hv = if hi >= 48 && hi <= 57 {
            (hi - 48).to_u64()
        } else {
            (hi - 97 + 10).to_u64()
        }
        let lv = if lo >= 48 && lo <= 57 {
            (lo - 48).to_u64()
        } else {
            (lo - 97 + 10).to_u64()
        }
        out.push((hv * 16 + lv).to_u8())
    }
    out
}

priv fn client_endpoint() -> parcel11_voip.DtlsEndpoint {
    let key = hex_bytes(
        "1111111111111111111111111111111111111111111111111111111111111111")
    let eph = hex_bytes(
        "3333333333333333333333333333333333333333333333333333333333333333")
    let random: Vec<u8> = []
    for i in 0..32 {
        random.push((i + 1).to_u8())
    }
    let cert = parcel11_voip
        .dtls_certificate_self_signed(
            key.clone(), "wa-voip", 1,
            "260101000000Z", "360101000000Z")
    parcel11_voip.dtls_endpoint_new(
        true, random, eph, key, cert, [])
}

priv fn server_endpoint() -> parcel11_voip.DtlsEndpoint {
    let key = hex_bytes(
        "2222222222222222222222222222222222222222222222222222222222222222")
    let eph = hex_bytes(
        "4444444444444444444444444444444444444444444444444444444444444444")
    let random: Vec<u8> = []
    for i in 0..32 {
        random.push((101 + i).to_u8())
    }
    let cert = parcel11_voip
        .dtls_certificate_self_signed(
            key.clone(), "wa-voip", 2,
            "260101000000Z", "360101000000Z")
    parcel11_voip.dtls_endpoint_new(
        false, random, eph, key, cert, hex_bytes(
            "5555555555555555555555555555555555555555555555555555555555555555"))
}

priv fn staged_server_flight()
    -> (parcel11_voip.DtlsEndpoint,
        parcel11_voip.DtlsEndpoint, Vec<u8>) {
    let client = client_endpoint()
    let server = server_endpoint()
    let out = parcel11_voip.dtls_client_start(
        move client, 0)
    client = out.endpoint
    let out = parcel11_voip.dtls_endpoint_handle(
        move server, out.flight.clone(), 0)
    server = out.endpoint
    let out = parcel11_voip.dtls_endpoint_handle(
        move client, out.flight.clone(), 0)
    client = out.endpoint
    let out = parcel11_voip.dtls_endpoint_handle(
        move server, out.flight.clone(), 0)
    server = out.endpoint
    (client, server, out.flight.clone())
}

priv fn record_datagrams(
    flight: Vec<u8>,
) -> Vec<Vec<u8>> {
    let records = parcel11_voip.dtls_records_parse(flight)
    let out: Vec<Vec<u8>> = []
    for i in 0..records.len() {
        out.push(parcel11_voip.dtls_record_encode(
            records[i].clone()))
    }
    out
}

priv fn accumulate(
    datagrams: Vec<Vec<u8>>, expect: str,
) -> parcel11_voip.DtlsPeerFlight {
    let acc = parcel11_voip.dtls_flight_acc_new()
    let flight = parcel11_voip.DtlsPeerFlight {
        bytes: [], complete: false, error: "",
    }
    for i in 0..datagrams.len() {
        let pushed = parcel11_voip.dtls_flight_acc_push(
            acc.clone(), datagrams[i].clone(), expect)
        acc = pushed.0
        flight = pushed.1
        if i + 1 < datagrams.len() {
            assert !flight.complete
        }
    }
    flight
}
"""

# Bodies keyed by check kind; {port} is filled per check.
BODIES = {
    "openssl_client_established": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip
            .dtls_peer_client_handshake(
                move client_endpoint(), "127.0.0.1:0",
                "127.0.0.1:{port}", 0)?
        assert done.error == ""
        assert done.endpoint.established
        assert !done.endpoint.peer_cert_der.is_empty()
        assert !done.endpoint.srtp_client_key.is_empty()
    }
""",
    "openssl_client_app": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip
            .dtls_peer_client_exchange(
                move client_endpoint(), "127.0.0.1:0",
                "127.0.0.1:{port}",
                std.bytes.of_str("hello-openssl"), 0)?
        assert done.error == ""
        assert done.endpoint.established
        assert done.app_data
            == std.bytes.of_str("pong-openssl\\n")
    }
""",
    "openssl_client_no_cr": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip
            .dtls_peer_client_exchange(
                move client_endpoint(), "127.0.0.1:0",
                "127.0.0.1:{port}",
                std.bytes.of_str("hello-openssl"), 0)?
        assert done.error == ""
        assert done.endpoint.established
        assert done.app_data
            == std.bytes.of_str("pong-openssl\\n")
    }
""",
    "openssl_server_established": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip
            .dtls_peer_server_handshake(
                move server_endpoint(),
                "127.0.0.1:{port}", 0)?
        assert done.error == ""
        assert done.endpoint.established
        assert !done.endpoint.peer_cert_der.is_empty()
        assert !done.endpoint.srtp_server_key.is_empty()
    }
""",
    "openssl_server_app": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip
            .dtls_peer_server_exchange(
                move server_endpoint(),
                "127.0.0.1:{port}",
                std.bytes.of_str("pong-blood"), 0)?
        assert done.error == ""
        assert done.endpoint.established
        assert done.app_data
            == std.bytes.of_str("hello-blood\\n")
    }
""",
    "openssl_server_no_cert": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip
            .dtls_peer_server_exchange(
                move server_endpoint(),
                "127.0.0.1:{port}",
                std.bytes.of_str("pong-blood"), 0)?
        assert done.error == ""
        assert done.endpoint.established
        assert done.endpoint.peer_cert_der.is_empty()
        assert done.app_data
            == std.bytes.of_str("hello-blood\\n")
    }
""",
    "flight_split": """    let staged = staged_server_flight()
    let client = staged.0
    let server = staged.1
    let flight = accumulate(
        record_datagrams(staged.2.clone()), "server")
    assert flight.complete
    assert flight.error == ""
    let out = parcel11_voip.dtls_endpoint_handle(
        move client, flight.bytes.clone(), 0)
    client = out.endpoint
    assert out.error == ""
    let flight = accumulate(
        record_datagrams(out.flight.clone()), "client")
    assert flight.complete
    let out = parcel11_voip.dtls_endpoint_handle(
        move server, flight.bytes.clone(), 0)
    server = out.endpoint
    assert out.error == ""
    assert server.established
    let flight = accumulate(
        record_datagrams(out.flight.clone()), "finished")
    assert flight.complete
    let out = parcel11_voip.dtls_endpoint_handle(
        move client, flight.bytes.clone(), 0)
    assert out.error == ""
    assert out.endpoint.established
""",
    "flight_fragmented": """    let staged = staged_server_flight()
    let client = staged.0
    let records = parcel11_voip.dtls_records_parse(
        staged.2.clone())
    let datagrams: Vec<Vec<u8>> = []
    for i in 0..records.len() {
        let record = records[i].clone()
        let messages = parcel11_voip.hs_messages(
            [record.clone()])
        if messages.len() == 1
            && messages[0].0.msg_type == 11 {
            let message = messages[0].0.clone()
            let split = 100u64
            let first_body: Vec<u8> = []
            for j in 0..split {
                first_body.push(message.body[j])
            }
            let rest_body: Vec<u8> = []
            for j in split..message.body.len() {
                rest_body.push(message.body[j])
            }
            let first = parcel11_voip
                .dtls_handshake_encode(
                    parcel11_voip.DtlsHandshake {
                        msg_type: 11,
                        length: message.length,
                        message_seq: message.message_seq,
                        fragment_offset: 0,
                        fragment_length: split,
                        body: first_body,
                    })
            let rest = parcel11_voip
                .dtls_handshake_encode(
                    parcel11_voip.DtlsHandshake {
                        msg_type: 11,
                        length: message.length,
                        message_seq: message.message_seq,
                        fragment_offset: split,
                        fragment_length:
                            message.length - split,
                        body: rest_body,
                    })
            datagrams.push(parcel11_voip
                .dtls_record_encode(
                    parcel11_voip.DtlsRecord {
                        content_type:
                            parcel11_voip.DTLS_CONTENT_HANDSHAKE,
                        version:
                            parcel11_voip.DTLS_VERSION_1_2,
                        epoch: 0, sequence: 90,
                        fragment: first,
                    }))
            datagrams.push(parcel11_voip
                .dtls_record_encode(
                    parcel11_voip.DtlsRecord {
                        content_type:
                            parcel11_voip.DTLS_CONTENT_HANDSHAKE,
                        version:
                            parcel11_voip.DTLS_VERSION_1_2,
                        epoch: 0, sequence: 91,
                        fragment: rest,
                    }))
        } else {
            datagrams.push(parcel11_voip
                .dtls_record_encode(record))
        }
    }
    let flight = accumulate(datagrams, "server")
    assert flight.complete
    assert flight.error == ""
    let out = parcel11_voip.dtls_endpoint_handle(
        move client, flight.bytes.clone(), 0)
    assert out.error == ""
    assert out.endpoint.phase == "wait_finished"
""",
    "no_cr_shape": """    let staged = staged_server_flight()
    let client = staged.0
    let records = parcel11_voip.dtls_records_parse(
        staged.2.clone())
    let flight: Vec<u8> = []
    for i in 0..records.len() {
        let messages = parcel11_voip.hs_messages(
            [records[i].clone()])
        if messages.len() == 1
            && messages[0].0.msg_type == 13 {
            continue
        }
        flight = parcel11_voip.hs_extend(
            flight, parcel11_voip.dtls_record_encode(
                records[i].clone()))
    }
    let out = parcel11_voip.dtls_endpoint_handle(
        move client, flight, 0)
    assert out.error == ""
    assert out.endpoint.phase == "wait_finished"
    let messages = parcel11_voip.hs_messages(
        parcel11_voip.dtls_records_parse(
            out.flight.clone()))
    assert messages.len() == 1
    assert messages[0].0.msg_type == 16
""",
    "empty_cert_shape": """    let staged = staged_server_flight()
    let client = staged.0
    let server = staged.1
    let out = parcel11_voip.dtls_endpoint_handle(
        move client, staged.2.clone(), 0)
    assert out.error == ""
    let records = parcel11_voip.dtls_records_parse(
        out.flight.clone())
    let flight: Vec<u8> = []
    for i in 0..records.len() {
        let messages = parcel11_voip.hs_messages(
            [records[i].clone()])
        if messages.len() == 1
            && messages[0].0.msg_type == 11 {
            let empty = parcel11_voip
                .dtls_handshake_encode(
                    parcel11_voip.dtls_handshake_new(
                        11, messages[0].0.message_seq,
                        [0, 0, 0]))
            flight = parcel11_voip.hs_extend(flight,
                parcel11_voip.dtls_record_encode(
                    parcel11_voip.DtlsRecord {
                        content_type:
                            parcel11_voip.DTLS_CONTENT_HANDSHAKE,
                        version:
                            parcel11_voip.DTLS_VERSION_1_2,
                        epoch: 0, sequence: 0,
                        fragment: empty,
                    }))
        } else if messages.len() == 1
            && messages[0].0.msg_type == 15 {
            continue
        } else {
            flight = parcel11_voip.hs_extend(flight,
                parcel11_voip.dtls_record_encode(
                    records[i].clone()))
        }
    }
    let out = parcel11_voip.dtls_endpoint_handle(
        move server, flight, 0)
    assert out.error == "bad_finished"
    assert out.endpoint.peer_cert_der.is_empty()
""",
    "flight_cap_alert": """    let big: Vec<u8> = []
    for i in 0..parcel11_voip.DTLS_PEER_FLIGHT_CAP + 1 {
        big.push(22)
    }
    let pushed = parcel11_voip.dtls_flight_acc_push(
        parcel11_voip.dtls_flight_acc_new(), big, "server")
    assert pushed.1.error == "flight_too_large"
    let alert = parcel11_voip.dtls_record_encode(
        parcel11_voip.DtlsRecord {
            content_type:
                parcel11_voip.DTLS_CONTENT_ALERT,
            version: parcel11_voip.DTLS_VERSION_1_2,
            epoch: 0, sequence: 0,
            fragment: [2, 40],
        })
    let pushed = parcel11_voip.dtls_flight_acc_push(
        parcel11_voip.dtls_flight_acc_new(), alert,
        "server")
    assert pushed.1.complete
    assert pushed.1.error == ""
""",
}

OPENSSL_KINDS = {
    "openssl_client_established",
    "openssl_client_app",
    "openssl_client_no_cr",
    "openssl_server_established",
    "openssl_server_app",
    "openssl_server_no_cert",
}


def gen(case, port) -> str:
    kind = case["kind"]
    if kind == "constants11av":
        return (
            f"    let a: u64 = {case['cap']}\n"
            "    assert a == 65536\n"
            "    assert parcel11_voip"
            ".DTLS_PEER_FLIGHT_CAP == a\n"
            f"    let b: u64 = {case['datagrams']}\n"
            "    assert b == 64\n"
            "    assert parcel11_voip"
            ".DTLS_PEER_DATAGRAM_CAP == b\n"
            f"    let c: u64 = {case['suite']}\n"
            "    assert parcel11_voip"
            ".DTLS_SUITE_ECDHE_ECDSA_AES128_GCM_SHA256"
            " == c\n"
            f"    let d: u64 = {case['profile']}\n"
            "    assert parcel11_voip"
            ".DTLS_SRTP_AES128_CM_SHA1_80 == d\n"
            f"    let e: u64 = {case['crc']}\n"
            "    assert parcel11_voip.sctp_crc32c("
            "std.bytes.of_str(\"123456789\")) == e\n")
    if kind == "stun_rfc5769_request":
        return (
            "    let request = hex_bytes("
            f"\"{case['request']}\")\n"
            "    match parcel11_voip.stun_message_type("
            "request.clone()) {\n"
            "        Option.Some(kind) =>"
            " assert kind == 1,\n"
            "        Option.None => assert false,\n"
            "    }\n"
            "    assert parcel11_voip"
            ".stun_verify_message_integrity(\n"
            "        request.clone(), std.bytes.of_str("
            f"\"{case['password']}\"))\n"
            "    assert parcel11_voip"
            ".stun_verify_fingerprint(request)\n")
    if kind == "stun_rfc5769_response":
        return (
            "    let response = hex_bytes("
            f"\"{case['response']}\")\n"
            "    assert parcel11_voip"
            ".stun_verify_message_integrity(\n"
            "        response.clone(), std.bytes.of_str("
            f"\"{case['password']}\"))\n"
            "    assert parcel11_voip"
            ".stun_verify_fingerprint(response.clone())\n"
            "    match parcel11_voip"
            ".ice_xor_mapped_address(response) {\n"
            "        Option.Some(mapped) => {\n"
            f"            assert mapped.0 == \"{case['ip']}\"\n"
            f"            assert mapped.1 == {case['port']}\n"
            "        },\n"
            "        Option.None => assert false,\n"
            "    }\n")
    return BODIES[kind].replace("{port}", str(port))


class Peer:
    """One OpenSSL process with captured output."""

    def __init__(self, argv, use_pty=False):
        self.argv = argv
        self.use_pty = use_pty
        self.proc = None
        self.master = None
        self.lines = []
        self.fed = False

    def start(self):
        if self.use_pty:
            self.master, slave = pty.openpty()
            self.proc = subprocess.Popen(
                self.argv, stdin=slave, stdout=slave,
                stderr=subprocess.STDOUT, close_fds=True)
            os.close(slave)
        else:
            self.proc = subprocess.Popen(
                self.argv, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True,
                bufsize=1)
        threading.Thread(
            target=self._read, daemon=True).start()

    def _read(self):
        if self.use_pty:
            while True:
                try:
                    chunk = os.read(self.master, 4096)
                except OSError:
                    return
                if not chunk:
                    return
                self.lines.append(
                    chunk.decode(errors="replace"))
        else:
            for line in self.proc.stdout:
                self.lines.append(line)

    def feed_once(self, text):
        if self.proc is None:
            return
        self.fed = True
        try:
            if self.use_pty:
                os.write(self.master, text.encode())
            else:
                self.proc.stdin.write(text)
                self.proc.stdin.flush()
        except (BrokenPipeError, OSError):
            pass

    def output(self):
        return "".join(self.lines)

    def stop(self):
        if self.proc is None:
            return
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)


def free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / ".tools" / "blood")
    openssl = shutil.which("openssl")
    if openssl is None:
        print("openssl CLI not found; the external-peer "
              "checks cannot run and do not skip",
              file=sys.stderr)
        return 1
    fx = json.loads(
        (contract / "fixtures" / "voip11av.json").read_text())
    cases = fx["cases"]
    ports = {}
    for case in cases:
        if case["kind"] in OPENSSL_KINDS:
            ports[case["kind"]] = free_port()
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case, ports.get(case['kind'], 0))}}}\n")
    name = "sealed_11av_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([PRELUDE] + parts))

    peers = {}
    with tempfile.TemporaryDirectory() as tmp:
        cert = str(Path(tmp) / "cert.pem")
        key = str(Path(tmp) / "key.pem")
        made = subprocess.run(
            [openssl, "req", "-x509", "-newkey", "ec",
             "-pkeyopt", "ec_paramgen_curve:prime256v1",
             "-keyout", key, "-out", cert, "-days", "3650",
             "-nodes", "-subj", "/CN=wa-voip"],
            capture_output=True, text=True, timeout=60)
        if made.returncode != 0:
            print(made.stdout, made.stderr, file=sys.stderr)
            return 1
        common = ["-dtls1_2", "-cipher",
                  "ECDHE-ECDSA-AES128-GCM-SHA256",
                  "-curves", "prime256v1", "-use_srtp",
                  "SRTP_AES128_CM_SHA1_80"]
        # Servers first: they wait in accept while the
        # harness compiles.
        for kind in ("openssl_client_established",
                     "openssl_client_app",
                     "openssl_client_no_cr"):
            if kind not in ports:
                continue
            argv = [openssl, "s_server", "-accept",
                    str(ports[kind]), "-cert", cert,
                    "-key", key, "-naccept", "1"] + common
            if kind != "openssl_client_no_cr":
                argv += ["-Verify", "1"]
            peer = Peer(argv, use_pty=True)
            peer.start()
            peers[kind] = peer
        env = dict(os.environ)
        env["BLOOD_NO_VERDICT_CACHE"] = "1"
        env["NO_COLOR"] = "1"
        blood_proc = subprocess.Popen(
            [blood, "test", name, "--timeout", "120"],
            cwd=overlay, env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True)
        # Clients once the harness server socket is bound;
        # feed lines once the peer output shows progress.
        deadline = time.time() + 1500
        last_feed = {}
        while blood_proc.poll() is None:
            if time.time() > deadline:
                blood_proc.kill()
                break
            for kind in ("openssl_server_established",
                         "openssl_server_app",
                         "openssl_server_no_cert"):
                if kind not in ports or kind in peers:
                    continue
                probe = socket.socket(
                    socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    probe.bind(("127.0.0.1", ports[kind]))
                    probe.close()
                    continue  # not bound yet
                except OSError:
                    probe.close()
                argv = [openssl, "s_client", "-connect",
                        f"127.0.0.1:{ports[kind]}"] + common
                if kind != "openssl_server_no_cert":
                    argv += ["-cert", cert, "-key", key]
                peer = Peer(argv)
                peer.start()
                peers[kind] = peer
            for kind in ("openssl_client_app",
                         "openssl_client_no_cr"):
                peer = peers.get(kind)
                if peer and "hello-openssl" in peer.output() \
                        and time.time() - last_feed.get(
                            kind, 0) > 2:
                    last_feed[kind] = time.time()
                    peer.feed_once("pong-openssl\n")
            for kind in ("openssl_server_app",
                         "openssl_server_no_cert"):
                peer = peers.get(kind)
                if peer and ("Verify return code"
                             in peer.output()
                             or "SSL handshake has read"
                             in peer.output()):
                    peer.feed_once("hello-blood\n")
            time.sleep(0.2)
        out, _ = blood_proc.communicate(timeout=60)
        # Give peers a moment to print, then stop them.
        time.sleep(1)
        for kind, peer in peers.items():
            peer.stop()
            print(f"--- openssl {kind} ---\n"
                  f"{peer.output()[-250:]}")
        sys.stdout.write(out[-1800:])
        if blood_proc.returncode != 0:
            return 1
        if f"passed={len(cases)}" not in out:
            print(f"expected {len(cases)} passed in {name}",
                  file=sys.stderr)
            return 1
    print(f"sealed parcel11 11av: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
