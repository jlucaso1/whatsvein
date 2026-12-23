# parcel2_noise

Noise XX, IK and XXfallback handshakes, XEdDSA, certificate chain
verification, protobuf handshake messages, framing and transport
counters. Blood std crypto only. No third-party dependencies.

All entry points take injected values. Nothing in the sealed paths
reads a clock or a random source. Handshake constructors take the
ephemeral secret, `xeddsa_sign` takes 64 randomness bytes, and
`verify_chain` takes the policy and the root public key.

## Files

- `state.blood` NoiseState. Split returns two `Transport` values.
- `transport.blood` NoiseCipher with an explicit counter, and the
  stateful `Transport` (seal and open).
- `keys.blood` Curve25519 clamp, public key, agreement, key parsing.
- `xeddsa.blood` XEdDSA sign and verify on Edwards25519 arithmetic.
- `proto.blood` HandshakeMessage, ClientHello, ServerHello,
  ClientFinish, CertChain and Details encode and parse.
- `cert.blood` `verify_chain` and `verify_server_cert`, with
  `CertPolicy.Strict` and `CertPolicy.DangerSkipCertChainVerify`.
- `handshake.blood` `XxClient`, `IkClient`, `IkFallback`,
  `XxServer`, `IkResponder` and `select_pattern`.
- `framing.blood` frame encode forms, `FrameDecoder`, edge routing
  preintro and header, and the poisonable `FrameEncoder`.
- `errors.blood` NoiseError, HandshakeError, EdgeRoutingError and
  SendError, each with `message()` and a code or kind accessor.
- `constants.blood` patterns, `WA_HEADER`, `WA_CERT_PUB_KEY` and
  frame limits.

`XxClient.finish` returns only the done state.
`XxClient.finish_with_client_finish` also returns the ClientFinish
message to send back. `IkClient.finish` returns `IkOutcome`, either
`Continue` or `Fallback`. Call `IkFallback.into_xx_client` to keep
going after a fallback signal.

## Check

```bash
blood check
blood test
```

The sealed parcel2 contract has no runnable checks yet, so the
verifier reports only `contract.checks_present` as failing. A bridge
runner still has to drive the sealed checks against this API.
