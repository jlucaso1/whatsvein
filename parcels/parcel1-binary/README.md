# Parcela 1 — wacore/binary em Blood (Author)

Implementação a partir de `contract/sealed/parcel1/PUBLIC_SPEC.md` + tabela
de tokens (`fixtures/tokens.json`, dado de protocolo entregue ao Author
conforme a spec §1; nenhum outro fixture/check/coverage foi lido, nem o
código da parcela 0). Blood 0.0.19 pinado, só std, zero deps.

## Arquivos

- `tokens.blood` — constantes + tabela (236 simples, 4×256 duplos) +
  índice ordenado p/ lookup binário (code <256 simples, senão
  256+dict*256+index).
- `errors.blood` — `BinaryError`/`JidError`, display/debug/clone/source,
  parse-int com gramática/mensagens do Rust, validação UTF-8 com
  `valid_up_to`/`error_len` (fast-path `std.bytes.validate_utf8`).
- `jid.blood` — Server (11), parse fast/ref/fallback, display/phash/non-ad,
  predicados, transformações, identidade com agent normalizado + hash.
- `node.blood` — Node/NodeRef/Attrs/AttrsRef/NodeValue/ValueRef/NodeStr,
  builder (receiver `move`, encadeável), navegação.
- `encode.blood` — classificação de string, JID no fio (tipado e
  cara-de-JID), 11 entrypoints de marshal, `Encoder`, `ByteWriter`
  (+ `VecWriter`/`FailWriter`).
- `decode.blood` — decoder por contexto (tag/chave/attr/conteúdo),
  pack/unpack/check_plain_payload, `OwnedNodeRef`.
- `attrs_parser.blood` — AttrParser/AttrParserRef com erros acumulados.
- `stream.blood` — NodeStream (open/next_child/close/finish/into_inflated).
- `zlib.blood` — `decompress_zlib_pooled`, `InflateReader`, `ZlibPool`.
- `diagnostics.blood` — ObservedId/ProtocolText/observe/NodeSummary.
- `serde.blood` — JSON manual nos shapes da spec (encode + decode).
- `parcel1_tests.blood`, `parcel1_more_tests.blood` — testes da spec +
  property roundtrip + bytes aleatórios sem trap.
- `bench_main.blood` — bench marshal/unmarshal (`blood build bench_main.blood`).

## Decisões de design

- Blood não tem globais: o pool zlib é um valor explícito `ZlibPool`
  (retenção/parked/warm/drain observáveis); leitores estacionam via
  `close(move r, mut pool)`. `decompress_zlib_pooled` livre usa pool
  temporário.
- Tipos "ref" (NodeRef/JidRef/ValueRef) carregam cópias owned: comportamento
  observável igual, sem lifetimes. Decode constrói owned de qualquer forma.
- InflateReader usa `std.compress.deflate.inflate_zlib_prefix_into`
  (stateless, retry do início) com crescimento em múltiplos de `chunk` e
  teto `max+1`; corrupção/adler/truncamento mapeados pras mensagens da spec.
- Token lookup binário sobre índice ordenado gerado; classificação de
  string em uma passada; encode direto de NodeRef sem converter pra Node.
- Chave de observação (diagnostics) é fixa no código (BLAKE3 derive-key);
  valor não pinado pela spec, estabilidade/distinção garantidas.
- Format byte: comprimido só quando `format == 2` (ver ambiguidades).

## Ambiguidades da spec (não inventadas em silêncio)

1. §2 diz "bit 2 ligado → inflar" mas também "format 1/3/255 sem bit 2 =
   plain" — 3 e 255 têm o bit 2 ligado. Segui os exemplos explícitos
   (3/255 plain ⇒ comprimido só `format == 2`); format 6/7/10 ficam plain
   nessa leitura. Se o oráculo usa teste de bit, é um fix de uma linha.
2. Display/debug exatos de `BinaryError`/`JidError` não estão na spec
   (só "pinados por variante"): usei wording estilo thiserror/Rust.
   Idem prefixo de clone-de-clone do erro Jid.
3. Mensagens serde do framework: reproduzi categoria e mensagens
   serde_json-like onde a spec registra (missing field, unknown variant,
   unknown server); linha/coluna só nos erros de sintaxe JSON.
4. `is_broadcast_list` vs `is_status_broadcast`: assumi
   status = user `status` @broadcast; lista = @broadcast com outro user.
5. `is_hosted`: device 99 ou server Hosted **ou HostedLid**; `is_pn`/`is_lid`
   exatos; `is_empty` = user vazio.
6. Split de JID textual no **último** `@`; agente removido no encode
   cara-de-JID sem teto de faixa; `_n`/agent removidos uma vez só;
   device `0` cara-de-JID não vira AD_JID (vai JID_PAIR sem device).
7. AD_JID device >255: escrevo token+domain antes de falhar (bytes
   parciais pinados pela spec, conteúdo exato não especificado).
8. Validação de domain AD após ler device+user; erros de truncamento
   vencem domain inválido nessa ordem.
9. Lista (LIST_8/16) em posição de tag/attr = `InvalidNode`, chave =
   `NonStringKey` (spec só fixa LIST_EMPTY e conteúdo).
10. AttrParser: `optional_bool(key, fallback)`, `bool`/`unix_time`
    ausente acumula `Required attribute 'K' not found`; erro de bool sem
    causa; `optional_jid` inválido acumula e devolve none.
11. NodeSummary: separadores/espaços, `attrs=N` total, tag conhecida =
    token/átomo, senão `unknown`; orçamento aplicado como descrito.
12. ProtocolText: átomos conhecidos = servers + status/true/false + tabela
    de tokens; código numérico renderiza verbatim (zeros à esquerda ficam).
13. `observe_str` de server pelado renderiza verbatim (c.us não colapsa);
    token pn# é hash só do user.
14. Stream: `depth()` = frames abertos; erro em `close` ao pular filhos
    aborta o resto do frame; `finish` sem raiz lida valida a raiz.
15. Zlib: truncado com progresso parcial = `"zlib stream truncated"`
    (sem "(no progress)"); `compressed_progress` = consumido do prefix
    inflate; `is_done` = ended && buffer vazio.
16. `Server.eq_str` compara grafia canônica (`c.us` ≠ Pn);
    `with_hosting` em server já hosted/família mantém; `device_key`
    devolve struct `{user, server, device}`.
17. `index_of_token` devolve code u64 (ver tokens.blood), não tupla.
18. NodeValue igualdade estrutural (String≠Jid mesmo renderizando igual);
    igualdade com string é pelo renderizado (`eq_str`).
