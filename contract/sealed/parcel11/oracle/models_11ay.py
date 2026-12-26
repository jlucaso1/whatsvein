"""Independent model for parcel 11 slice 11ay: live SCTP
association against an independent stack.

Constants are the RFC 4960/8831/8832 wire values and the
oracle stack's fixed association parameters. The external
peer is the independent SCTP stack in sctp_server_11ay.py
(Python stdlib, RFC-derived), driven by the sealed runner
as a test oracle only; it is not usrsctp or a kernel
stack, neither of which is reachable in this environment
or on CI. Browser interop, multihoming, RECONFIG, PCM
sample-exactness and live-call proof stay out.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
PORT = 5000
RTO_MS = 400
MAX_RETRANSMITS = 6
FRAGMENT = 1000
STREAMS = 16
PEER_TAG = 0x5EED0001
PEER_INITIAL_TSN = 7000
NEGOTIATED_STREAMS = 8
COOKIE_LEN = 36
PAYLOAD = "sctp-payload-11ay"
LARGE_PAYLOAD_LEN = 8000
