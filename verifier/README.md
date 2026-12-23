# Verifier — parcela 0 (e seguintes)

Código puro e determinístico (Python 3, só stdlib). Nenhum modelo declara
veredito: quem declara é `verify.py`, a partir de hashes SHA-256, exit codes
e contagens. Mesmo contrato + mesmo candidato ⇒ mesmo veredito (durations
variam, decisões não).

## Como rodar

```bash
cd ~/workspace/whatsapp-blood
python3 verifier/verify.py            # defaults: contract/sealed/parcel0 + parcels/parcel0-spike
echo $?                               # 0=PASS  1=FAIL  2=erro do próprio verifier
cat verifier/verdict.txt              # texto; verifier/verdict.json é a forma máquina
python3 verifier/selftest.py          # prova o harness com fixtures sintéticos (5 casos)
```

Opções úteis: `--contract DIR --candidate DIR --blood BIN --parcel NOME
--out JSON --text-out TXT --timeout SEG --max-loc N --max-tokens N
--allow-unlisted --no-exec --keep-work` (ver `--help`).

`--no-exec` só confere hashes + métricas; checks de execução ficam
`skipped` e o veredito **não** pode ser PASS (skip ≠ pass, sempre).

## O que ele confere, nesta ordem

1. `contract.present` — diretório do contrato existe.
2. `contract.manifest_present` — `MANIFEST.json` | `MANIFEST` |
   `manifest.json` | `SHA256SUMS.txt` | `SHA256SUMS` na raiz do contrato.
3. `contract.manifest_hashes` — todo arquivo listado existe e o SHA-256
   bate; e todo arquivo presente está listado (arquivo não selado = FAIL;
   `--allow-unlisted` relaxa). Paths que escapam do contrato = FAIL.
   `MANIFEST.sha256` companheiro (lista todos os selados + `MANIFEST.json`)
   é verificado linha a linha, não conta como não-selado.
4. `contract.checks_present` — ≥1 check executável (ver formato abaixo).
5. `candidate.present` — candidato existe, tem `package.blood` e ≥1 `.blood`.
6. `metrics.loc_gate` / `metrics.tokens_gate` — só se houver gate
   (`"gates"` no manifest JSON ou `--max-loc/--max-tokens`).
7. `candidate.blood_check` — `blood check` numa cópia descartável (overlay).
8. `candidate.blood_test` — `blood test` no overlay ainda sem checks
   selados; exige summary parseável, `failed=0`, `refused=0`.
9. `sealed.<path>` — um por check selado. **Só rodam se os hashes do
   contrato verificaram**; contrato adulterado/não selado ⇒ checks
   `skipped` e veredito FAIL (rodar check adulterado não prova nada).

PASS exige: zero `fail` **e** zero `skipped`. Contrato ou candidato
ausente ⇒ FAIL nomeando o que falta (nunca PASS por vacuidade: check
`.blood` com 0 testes executados também é FAIL).

O overlay vive em `verifier/.work/` no disco do workspace, nunca em `/tmp`
(tmpfs de 512 MB; o store do Blood sozinho passa de 70 MB). Candidato e
contrato nunca são mutados. `BLOOD_NO_VERDICT_CACHE=1` é forçado: veredito
cacheado do Blood nunca é aceito. Timeout por comando (default 600 s),
mata o process group inteiro.

## Formato do contrato selado

```
contract/sealed/parcel0/
  MANIFEST.json        (ou MANIFEST / SHA256SUMS em formato sha256sum)
  fixtures/            dados dos checks; hash-verificados e copiados
                       para <overlay>/sealed_fixtures/
  checks/              checks executáveis (abaixo)
```

Manifest JSON:

```json
{
  "parcel": "parcel0",
  "files": {"fixtures/vetor1.bin": "<sha256hex>", "checks/check_codec.blood": "<sha256hex>"},
  "checks": ["checks/check_codec.blood"],
  "gates": {"max_loc": 4000, "max_tokens": 30000}
}
```

`files` também aceita lista de `{"path": ..., "sha256": ...}`. `checks` e
`gates` são opcionais: sem `checks`, vale a varredura de `checks/`.
Manifest texto: linhas `<sha256hex>  <path>` (formato `sha256sum`),
`#` comenta.

Checks suportados (qualquer outro sufixo em `checks/` = FAIL, nunca skip
silencioso; `*.md`/`*.txt` são documentação e ignorados):

| sufixo | como roda | passa se |
|---|---|---|
| `.blood` | copiado para `<overlay>/sealed_checks/`, `blood test <arquivo>` — pode referenciar namespaces do candidato | exit 0, summary com `passed≥1`, `failed=0`, `refused=0` |
| `.py` | `python3 <arquivo>`, cwd=overlay | exit 0 |
| `.sh` | `bash <arquivo>`, cwd=overlay | exit 0 |
| `.json` | `{"argv": [...], "expect_exit": 0, "expect_stdout_contains": "...", "timeout_s": N}` sem shell; placeholders `{candidate} {contract} {fixtures} {blood} {overlay}` | exit esperado (+ substring, se dada) |

Ambiente dos checks `.py/.sh/.json`: `CANDIDATE_DIR`, `CONTRACT_DIR`,
`FIXTURES_DIR`, `BLOOD_BIN`, `OVERLAY_DIR`.

## Métricas (LOC/tokens)

`metrics.py` é o contador único, usado aqui e no baseline Rust
(`bench/`), para os números serem comparáveis entre linguagens:
`lines` físicas; `loc` = linhas com código fora de comentário;
`tokens` = tokens lexicais fora de comentário/whitespace (identificador,
número e literal string/char = 1; cada pontuação = 1, logo `->` = 2;
lifetime Rust `'a` = 2). Aproximação documentada, aplicada igual a todos.
O veredito JSON traz por arquivo + totais, hash da árvore do contrato e do
candidato e a versão do Blood — o veredito fica amarrado aos inputs exatos.

## Selftest

`selftest.py` cria os próprios fixtures sintéticos em
`verifier/.work-selftest/` e roda o verifier como subprocesso:
(A) contrato+candidato sintéticos que satisfazem ⇒ PASS;
(B) candidato vazio ⇒ FAIL; (C) fixture adulterado pós-selo ⇒ FAIL e
checks selados recusados; (D) contrato ausente ⇒ FAIL nomeado;
(E) teste próprio do candidato falhando ⇒ FAIL.
Blood é lento para sincronizar store novo: espere ~2–3 min no total
nesta VM compartilhada.
