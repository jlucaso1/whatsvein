"""Independent model for parcel 11 slice 11at: transport
loopback interop over real UDP sockets.

Constants are the oracle wire values at the pin, read not
executed. A host that refuses UDP bind reports blocked
(slice 11d precedent); CI executes the real socket path.
External-peer interop stays out.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
RELAY_DATAGRAM_BUF = 8192
TURN_CHANNEL = 16384
SCTP_VTAG = 777
DTLS_FLIGHTS = 6
