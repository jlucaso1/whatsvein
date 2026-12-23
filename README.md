# whatsvein

Port 100% de [oxidezap/whatsapp-rust](https://github.com/oxidezap/whatsapp-rust)
para a linguagem [Blood](https://blood-lang.org/) — só std + pkg oficiais da
linguagem, zero dependências de terceiros.

**Estado: em andamento, pre-alpha. Não use em produção.** O Blood é early
pre-alpha (crypto/TLS unaudited) e este port ainda não cobre todas as
features do whatsapp-rust.

## Método (nanolize adaptado)

Contrato selado por parcela antes de código; Test designer nunca vê código
Blood; Author nunca vê check selado; Verifier (código puro em `verifier/`)
declara o veredito. Oráculo duplo: Rust (comportamento) + WA Web/whatspec
(protocolo). Aceite por parcela: 100% dos checks selados, coverage >= 95%,
bench A/B sem regressão > 5% em caminho quente, tamanho medido — redução
nunca comprada com check removido.

## Parcelas

0 spike codec+Noise · 1 binary · 2 noise/crypto/XEdDSA · 3 libsignal
(+Kyber do zero) · 4 waproto/appstate · 5 transporte/cliente mínimo ·
6 core/cliente · 7 storage · 8 wam/metrics · 9 VoIP.

Decisões registradas em `docs/DECISIONS.md`.

## Toolchain pinado

Blood 0.0.19, archive oficial verificado por SHA-256 em
`tools/SHA256SUMS.txt`. Baixar `blood-0.0.19-linux-x86_64.tar.gz` da release
v0.0.19 de anomalyco/blood, `sha256sum -c`, extrair em
`tools/blood-0.0.19/` (blood + std-store juntos). Requer Clang 16+.

```bash
export PATH=$PWD/tools/blood-0.0.19:$PATH
(cd parcels/parcel0-spike && blood check && blood test)
python3 verifier/verify.py   # veredito da parcela 0 contra o contrato selado
```

## Licença

MIT, mesma do whatsapp-rust.
