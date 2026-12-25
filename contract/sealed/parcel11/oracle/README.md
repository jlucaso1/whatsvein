# Oracle provenance

`seal_11a.py` regenerates `../fixtures/voip_media.json`,
`../checks.json`, `../checks.md`, `MANIFEST.json`, and
`MANIFEST.sha256`.

Tables and rules were transcribed from whatsapp-rust at
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`:
`wacore/src/voip/demux.rs`, `fec.rs`, `fec_receive.rs`,
`e2e_srtp.rs`, `audio.rs`, `group_audio.rs`, `codec_probe.rs`, and
the support files `opus_packet.rs`, `warp.rs`, `rtp.rs`, `rtcp.rs`,
`voip_control/audio_format.rs`, `voip_control/mod.rs`
(`VideoFecConfig`), and `voip_control/kdf.rs` (HKDF shape).
Expected values are computed in Python from those rules,
independently of the Blood candidate: hashlib/hmac for
SHA-1/SHA-256/HKDF and a transcribed AES-128 for the CTR paths.
The Rust oracle was read, not executed, for this slice.

```sh
python3 contract/sealed/parcel11/oracle/seal_11a.py
```

# Oracle seal for parcel 11 slice 11b
`seal_11b.py` transcribes the pure decision rules of oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2` into independent
Python models and computes every fixture expectation from
them. The Rust oracle was read, not executed. The candidate
Blood code is not imported, parsed or consulted.
Regenerate from the repository root:
```bash
python3 contract/sealed/parcel11/oracle/seal_11b.py

# Oracle seal for parcel 11 slice 11d
`seal_11d.py` appends after P11-0989, computing every
expectation from the independent Python models in
`seal_11d_models.py` transcribed from oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2` (read, not
executed) and RFC 8445/7675, 6347/5246/5288, 4960/8832.
Regenerate from the repository root:
```bash
python3 contract/sealed/parcel11/oracle/seal_11d.py
```
