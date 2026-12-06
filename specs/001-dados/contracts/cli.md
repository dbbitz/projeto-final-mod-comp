# Contrato da CLI `plumas`

Uso: `uv run python -m plumas <subcomando> [opções]`, executado na raiz do repositório.

Regras gerais:

- Toda configuração vem de `configs/dados.yaml` (ou de `--config`). Opções da linha de comando só
  sobrescrevem valores explicitamente e ficam registradas.
- Todo subcomando que lê um original confere o SHA-256 antes. Se houver divergência, sai com código 3 e
  nomeia o arquivo (US1, cenário 3).
- Todo subcomando que grava artefatos grava também um registro de execução em `experiments/runs/`
  (FR-022).
- Nenhum subcomando escreve em `media/` nem altera arquivos em `data/raw/` já catalogados (FR-001).
- Arquivo ilegível ou corrompido é reportado sem interromper os demais (caso-limite); o código de saída
  final reflete o pior caso.

Códigos de saída:

| Código | Significado |
|---|---|
| 0 | sucesso |
| 1 | erro de uso ou configuração |
| 2 | validação falhou (ficha, anotação ou divisão) |
| 3 | integridade violada (hash divergente) |
| 4 | arquivo ilegível (outros arquivos foram processados) |

---

## `catalogar`

```
plumas catalogar <caminho em media/> --id <slug>
```

Copia o arquivo para `data/raw/<id>/`, confere o hash da cópia e cria `data/metadata/originais/<id>.yaml`
com os campos lidos do arquivo (resolução, taxa, duração, rotação, EXIF/contêiner). Os demais campos
saem como `desconhecido`, para preenchimento manual. Recusa um `id` existente ou um hash já catalogado
com outro `id`.

**Saída (stdout)**: id, sha256 e lista de campos ainda `desconhecido`.

## `validar`

```
plumas validar [--id <slug>]...
```

Valida as fichas contra o esquema, confere os hashes, calcula `usos_permitidos` e lista os bloqueios
(FR-005, SC-006). Sem `--id`, valida o catálogo inteiro.

**Saída**: tabela por original (`id`, `autoria`, `usos`, `bloqueios`, `campos desconhecidos`) e
`data/metadata/relatorio_validacao.json`. Código 2 se alguma ficha for inválida, mas não por ter campos
`desconhecido`, que são válidos.

## `extrair`

```
plumas extrair [--id <slug>]... [--taxa 2]
```

Extrai quadros (R5) para `data/derived/frames/<id>/fps<taxa>-png/`, com `manifesto.json`, e grava o
resumo versionado em `data/metadata/quadros/`. Imagens geram um único quadro `_f000000` com as
transformações de orientação e conversão. Execução idempotente: com a mesma entrada e configuração, os
bytes são idênticos (SC-003).

## `deduplicar`

```
plumas deduplicar [--limiar 6] [--folha-contatos]
```

Calcula o pHash de todos os quadros e negativos públicos e grava `data/metadata/quase_duplicatas.json`
com os pares de distância ≤ limiar. Em seguida, marca `selecionado_para_anotacao = false` nos quadros
redundantes de uma mesma sequência (FR-010). Com `--folha-contatos`, gera
`data/derived/dedup/folha_contatos.png` com pares de distância 4–9 para a conferência visual
(FR-009), e esta é registrada com `plumas deduplicar --confirmar-limiar "<observação>"`.

## `negativos-publicos`

```
plumas negativos-publicos baixar
plumas negativos-publicos revisar --id <id> --estado revisado_sem_fumaca|descartado --tipo <tipo>
```

`baixar` lê `data/metadata/negativos_publicos.yaml` (lista de URLs escolhida conforme R8), baixa para
`data/external/figlib/` e confere ou grava o SHA-256. `revisar` registra a revisão manual (FR-019).

## `dividir`

```
plumas dividir [--semente 42] [--finalizar]
```

Monta os grupos (R7), atribui subconjuntos, verifica vazamento e grava `data/splits/divisao_v<N>.yaml`
como `provisoria`. Com `--finalizar`, exige as condições de transição (data-model) e grava como
`final`. Recusa com código 2 e lista os grupos e pares cruzados se houver vazamento (US3, cenário 2).
Recusa alterar uma divisão `final` (FR-015).

## `anotacao`

```
plumas anotacao preparar --divisao <v> [--subconjunto treino|validacao|teste]
plumas anotacao importar <export CVAT XML> --lote <nome>
plumas anotacao validar --lote <nome>
```

`preparar` gera a lista de quadros selecionados e o arquivo de rótulos do CVAT (rótulo `pluma`, com
atributos, e a tag `revisado`). `importar` converte o XML em YOLO + `atributos.json` (R10). `validar`
aponta os erros listados no data-model (US4, SC-007).

## `p5`

```
plumas p5 --lote <lote do teste>
```

Aplica o critério fixado (FR-021) às caixas do teste e grava `data/metadata/decisao_p5.json` com
histogramas em pixels e em fração da imagem (aparentes, FR-023).
