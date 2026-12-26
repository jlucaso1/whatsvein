"""Independent model for parcel 11 slice 11av: external
DTLS peer interop.

Constants are the oracle wire values at the pin, read not
executed, plus the RFC 5769 STUN vectors and the CRC-32c
check value. The independent peer is OpenSSL DTLS 1.2
(ECDHE-ECDSA-AES128-GCM-SHA256 with use_srtp), driven by
the sealed runner as a test oracle only. Browser/rtc-dtls
interop and a live relay stay out.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
FLIGHT_CAP = 65536
DATAGRAM_CAP = 64
SUITE = 49195
SRTP_PROFILE = 1
CRC32C_CHECK = 3808858755
STUN_PASSWORD = "VOkJxbRl1RmTxUk/WvJxBt"
# RFC 5769 section 2.1 sample request.
STUN_REQUEST = (
    "000100582112a442b7e7a701bc34d686fa87dfae"
    "802200105354554e207465737420636c69656e74"
    "002400046e0001ff"
    "80290008932ff9b151263b36"
    "000600096576746a3a68367659202020"
    "000800149aeaa70cbfd8cb56781ef2b5b2d3f249c1b571a2"
    "80280004e57a3bcf")
# RFC 5769 section 2.2 sample IPv4 response: mapped
# 192.0.2.1 port 32853.
STUN_RESPONSE = (
    "0101003c2112a442b7e7a701bc34d686fa87dfae"
    "8022000b7465737420766563746f7220"
    "002000080001a147e112a643"
    "000800142b91f599fd9e90c38c7489f92af9ba53f06be7d7"
    "80280004c07d4c96")
MAPPED_IP = "192.0.2.1"
MAPPED_PORT = 32853
