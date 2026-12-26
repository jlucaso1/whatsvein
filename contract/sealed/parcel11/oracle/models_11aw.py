"""Independent model for parcel 11 slice 11aw: live
TURN/STUN relay.

Constants are the RFC 5389/8656 wire values. The
independent peer is the minimal TURN/STUN server in
turn_server_11aw.py (Python stdlib, RFC-derived), driven
by the sealed runner as a test oracle only. SCTP against
an external stack, browser interop and live-call proof
stay out.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
REFRESH_ERROR = 276
PERMISSION_ERROR = 280
CHANNEL_BIND_ERROR = 281
MAX_CHALLENGES = 4
USERNAME = "wa-user"
PASSWORD = "wa-pass"
REALM = "example.org"
CHANNEL_NUMBER = 16385
PAYLOAD = "relay-payload-11aw"
LARGE_PAYLOAD_LEN = 4000
