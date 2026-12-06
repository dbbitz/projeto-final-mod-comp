# Modelo de dados: Dados, metadados e divisão

**Feature**: `001-dados` | **Data**: 2026-12-05 | **Spec**: [spec.md](spec.md) | **Pesquisa**: [research.md](research.md)

Todas as entidades são persistidas como arquivos YAML ou JSON versionados, validados por JSON Schema
em `src/plumas/schemas/`. Exemplos concretos estão em [contracts/formatos.md](contracts/formatos.md).

## Convenção para valores desconhecidos (FR-004)

Todo campo de metadado obrigatório aceita três formas:

| Forma | Exemplo | Significado |
|---|---|---|
| Valor | `fuso: "-03:00"` | conhecido |
| Estimado | `{valor: ..., metodo: "...", incerteza: "..."}` | estimado, com método e incerteza obrigatórios |
| Desconhecido | `desconhecido` | não se sabe; nunca preencher com um palpite |

Um campo ausente é erro de validação: o desconhecimento deve ser explícito.

---

## Original

Vídeo ou imagem imutável. Ficha em `data/metadata/originais/<id>.yaml`; arquivo em
`data/raw/<id>/<nome original>`.

| Campo | Tipo | Regras |
|---|---|---|
| `id` | slug `[a-z0-9-]+` | único no catálogo |
| `tipo` | `video` \| `imagem` | |
| `arquivo` | caminho relativo a `data/raw/` | |
| `origem_em_media` | caminho em `media/` | de onde foi copiado |
| `sha256` | hex de 64 caracteres | conferido antes de cada processamento (FR-002) |
| `autoria` | `grupo` \| `terceiros` \| `desconhecida` | FR-006: só `video-fogos.MP4` é `grupo`; os demais de `media/` são `terceiros` (clarificação 3) |
| `fonte` | texto | quem gravou ou de onde veio |
| `licenca` | texto ou `desconhecido` | |
| `inicio_utc` | ISO 8601 UTC, estimado ou `desconhecido` | início da gravação |
| `fuso_original` | `±HH:MM` ou `desconhecido` | |
| `local` | `{lat, lon, alt_m?, incerteza_m, descricao}` ou `desconhecido` | coordenadas da câmera ou da área |
| `azimute_graus` | 0–360, estimado ou `desconhecido` | direção para onde a câmera aponta |
| `inclinacao_graus` | número, estimado ou `desconhecido` | |
| `camera` | texto ou `desconhecido` | |
| `resolucao` | `{largura, altura}` | lida do arquivo, já orientada |
| `taxa_quadros` | número ou `null` (imagem) | lida do arquivo |
| `duracao_s` | número ou `null` | |
| `rotacao_graus` | inteiro | metadado de rotação do arquivo |
| `condicoes` | lista de textos | ex.: `noite`, `camera_na_mao`, `texto_sobreposto`, `topo_cortado` |
| `camera_estavel` | booleano ou `desconhecido` | requisito da P3 |
| `pluma_cortada` | booleano ou `desconhecido` | requisito da P3 |
| `posicao_fonte` | texto ou `desconhecido` | |
| `evento` | id de Evento | |
| `sequencia` | texto | identifica a gravação contínua |
| `observacoes` | texto | ex.: "arquivo reexportado; `creation_time` é a data da exportação" |

**Campo derivado (calculado na validação, não editado à mão): `usos_permitidos`** (FR-005)

| Uso | Regra |
|---|---|
| `teste_positivo` | `autoria = grupo` e `tipo = video` |
| `treino_validacao` | `autoria ≠ grupo` |
| `P3` | `tipo = video`, `camera_estavel = true` e `pluma_cortada = false` |
| `P4` | `P3`, `inicio_utc`, `local` e `azimute_graus` conhecidos ou estimados |

Cada uso bloqueado vem acompanhado dos campos que o bloqueiam.

**Estado esperado para o catálogo atual**

| id | autoria | Usos | Bloqueios |
|---|---|---|---|
| `fogos-arena` | grupo | teste_positivo | P3: `camera_estavel = false`; P4: P3 e `azimute_graus` |
| `caio-fixo` (`video-fabrica-caio.mp4`) | terceiros | treino_validacao | P3: `pluma_cortada = true` (topo cortado) |
| `caio-movel` (`pluma-incendio-fabrica.mp4`) | terceiros | treino_validacao | P3: câmera em veículo |
| `caio-rodovia` (`novo-projeto-2-.avif`) | terceiros | treino_validacao | imagem |
| `navio` | terceiros | treino_validacao | imagem |
| `prototipo-1`, `prototipo-2` | terceiros | treino_validacao | imagem; sem metadados |

**Conflito com o roteiro**: o `docs/ROTEIRO.md` e o registro de 2026-12-05 usam o `caio-fixo` como
piloto da P3, mas o topo cortado o bloqueia pelo FR-005. O plano trata esse uso como **exploratório**
(desenvolver e testar o código da etapa 004), fora das conclusões da P3, até a etapa 004 decidir se uma
pluma cortada é tolerável. Consequência: hoje nenhum vídeo é elegível para conclusões da P3.

## Evento

Ocorrência física. Lista em `data/metadata/eventos.yaml`.

| Campo | Tipo | Regras |
|---|---|---|
| `id` | slug | único |
| `descricao` | texto | |
| `certeza` | `confirmado` \| `suspeito` | `suspeito` agrupa por precaução (caso-limite "evento incerto") |

Eventos iniciais: `incendio-caio` (suspeito: `caio-fixo`, `caio-movel`, `caio-rodovia`), `fogos-arena-2023-02-11`,
`navio`, `prototipo` (as duas imagens do protótipo, por precaução).

## Quadro

Imagem derivada. Manifesto em `data/derived/frames/<id>/fps<r>-png/manifesto.json` (não versionado) e
resumo versionado em `data/metadata/quadros/<id>_fps<r>.json` (lista de ids e hashes).

| Campo | Tipo | Regras |
|---|---|---|
| `id` | `<original>_f<índice:06d>` | imagens: `<original>_f000000` |
| `original` | id de Original | |
| `indice` | inteiro ≥ 0 | posição no fluxo decodificado |
| `t_s` | número ≥ 0 | PTS em segundos (FR-008) |
| `instante_utc` | ISO 8601 ou `desconhecido` | `inicio_utc + t_s`; herda a incerteza do início |
| `arquivo` | caminho | PNG |
| `sha256` | hex | |
| `phash` | hex de 16 caracteres | 64 bits |
| `transformacoes` | lista ordenada de Transformação | |
| `selecionado_para_anotacao` | booleano | `false` para quase-duplicatas redundantes (FR-010), sem apagar |

## Transformação

| Campo | Tipo | Exemplo |
|---|---|---|
| `ordem` | inteiro | 1 |
| `operacao` | enum: `decodificar`, `rotacionar`, `converter_formato`, `redimensionar`, `recortar` | `rotacionar` |
| `parametros` | objeto | `{graus: 90}` |

## Negativo público

Extensão de Quadro para itens do FIgLib (`autoria = terceiros`, `licenca = CC BY-NC 4.0`). Lista
versionada em `data/metadata/negativos_publicos.yaml`.

| Campo | Regras |
|---|---|
| `id` | `figlib-<sequência>_<epoch>` |
| `sequencia` | pasta do FIgLib; é o grupo |
| `deslocamento_s` | ≤ −600 (R8) |
| `url` | URL de download |
| `sha256` | hash do arquivo baixado |
| `phash` | pHash de 64 bits, calculado no download, usado na deduplicação |
| `tipo_negativo` | nuvem, neblina, névoa seca, poeira, reflexo, céu claro (FR-019) |
| `revisao` | `pendente` \| `revisado_sem_fumaca` \| `descartado` |
| `proprio` | sempre `false` |

## Grupo

Calculado pela divisão (union-find), não editado à mão.

| Campo | Regras |
|---|---|
| `id` | `g-<menor id de item do grupo>` |
| `itens` | ids de Original ou Negativo público |
| `ligacoes` | motivo de cada união: `evento`, `sequencia`, `quase_duplicata (d=…)` |
| `subconjunto` | `treino` \| `validacao` \| `teste` |

## Anotação

Gerada a partir do XML do CVAT. Versionada em `data/annotations/<lote>/`.

| Campo | Regras |
|---|---|
| `quadro` | id de Quadro |
| `estado` | `nao_anotado` \| `revisado` (US4, cenário 2) |
| `caixas[]` | `{x_centro, y_centro, largura, altura}` normalizados em [0, 1] (aparentes, FR-023), `tipo_visual`, `fonte`, `fundida` |

Validações (US4, cenário 1): caixa fora de [0, 1]; largura ou altura ≤ 0; classe diferente de `pluma`;
valor de atributo fora da lista; quadro `revisado` de um negativo com caixa; quadro inexistente no
manifesto.

## Divisão

Arquivo versionado `data/splits/divisao_v<N>.yaml`.

| Campo | Regras |
|---|---|
| `versao` | inteiro crescente |
| `estado` | `provisoria` → `final` (transição única; uma final nunca é editada, FR-015) |
| `semente` | inteiro |
| `config` | cópia da configuração efetiva (data, versões e commit ficam no registro de execução de `dividir`, para que a mesma entrada gere o mesmo arquivo, SC-003) |
| `justificativa` | obrigatória a partir da v2 |
| `grupos` | lista de Grupo com subconjunto |
| `contagens` | grupos e itens por subconjunto; desvio em relação a 80/20 |
| `verificacao` | `{grupos_cruzados: [], pares_quase_identicos_cruzados: []}`, ambos vazios (FR-014) |
| `pendencias` | por que ainda é provisória (ex.: `sem_negativos_no_teste`, `limiar_phash_nao_conferido`) |

**Transição para `final`**: exige teste com ≥ 1 grupo positivo próprio e ≥ 1 grupo de negativos,
verificação vazia e conferência visual do pHash registrada.

## Registro de execução

`experiments/runs/<AAAAMMDDTHHMMSSZ>_<comando>.json` (FR-022): `comando`, `argumentos`, `config`,
`semente`, `versoes` (python, bibliotecas, `git_commit`, `git_sujo`), `entradas[] {caminho, sha256}`,
`saidas[] {caminho, sha256}`, `inicio_utc`, `fim_utc`, `status`.

## Decisão P5

`data/metadata/decisao_p5.json` (FR-021, SC-008): critério fixado (`menor_lado_px < 32` em entrada de
640 px no maior lado; limiar de 20 %), número de caixas do teste, número de pequenas, fração,
`p5_entra` (booleano) e histogramas em pixels e em fração da imagem (aparentes).
