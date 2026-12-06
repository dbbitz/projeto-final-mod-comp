# Modelo de dados (Fase 1): Análise temporal

Medidas aparentes em todas as entidades (Princípio III). Coordenadas da imagem: origem no canto
superior esquerdo, x para a direita, y para baixo.

## Execução de propagação

Gravada em `data/masks/<execucao>/execucao.json`, no formato das execuções do SAM (etapa 003), com:

| Campo | Descrição |
|---|---|
| `execucao` | `prop-<sequencia>-<hash8>` |
| `fonte.tipo` | `propagacao` |
| `fonte.partida` | `{quadro, lote, caixa_xyxy_px, sha256_lote}` |
| `sequencia` | id do original (`caio-fixo`) |
| `quadros` | ids dos quadros, em ordem de `t_s` |
| `configuracao` | cópia efetiva de `configs/temporal.yaml` |
| `modelo` | `{nome, sha256}` do checkpoint |
| `ambiente` | versões e commit, como nas etapas anteriores |
| `n_propostas`, `n_lacunas`, `duracao_s` | resumo |

**Regras**: o id depende de modelo, configuração, partida e hashes dos quadros; uma execução com o
mesmo id nunca é sobrescrita.

## Proposta propagada

Entrada de `propostas.json` (formato da etapa 003), com diferenças:

| Campo | Descrição |
|---|---|
| `id` | `<quadro>-c0` |
| `quadro`, `original`, `largura`, `altura` | como na etapa 003 |
| `caixa_xyxy_px` | caixa envolvente da máscara propagada (a caixa de partida só no quadro de partida) |
| `escore_presenca` | escore de presença do objeto devolvido pelo modelo |
| `distancia_partida` | número de quadros até a partida (0 na partida) |
| `mascara` | `{arquivo, sha256}` da máscara final |
| `marcas` | `truncada`, `vazamento`, `pequena`, `vazia` (etapa 003) |

**Estados de revisão**: `pendente → aceita | corrigida | rejeitada`, com histórico (etapa 003).

**Lacunas da execução**: quadro sem proposta, com motivo `objeto_perdido` (escore ≤ 0) ou
`mascara_vazia`.

## Associação

Uma linha por par de quadros consecutivos `(t, t+1)` da sequência:

| Campo | Descrição |
|---|---|
| `quadro_a`, `quadro_b` | ids |
| `iou_mascaras` | IoU das máscaras utilizáveis; vazio se um dos lados é lacuna |
| `distancia_centroides_px_aparente` | distância entre centroides |
| `resultado` | `associada`, `quebra` (IoU < limiar) ou `lacuna` (um dos lados sem máscara) |

## Linha da série temporal

Uma linha por quadro da sequência (64 linhas no `caio-fixo`):

| Campo | Descrição |
|---|---|
| `quadro`, `instante_s` | id e tempo relativo ao início do vídeo |
| `pluma` | identificador do trecho contínuo (`p1`, `p2`, …); vazio em lacunas |
| atributos aparentes | os da etapa 003 (área, largura, altura, razão, centroide, orientação, fração, componentes, marcas) |
| `lacuna` | motivo (`pendente`, `rejeitada`, `mascara_vazia`, `objeto_perdido`) ou vazio |

**Regras**: lacunas têm todos os atributos vazios; uma quebra inicia nova `pluma`.

## Deslocamento

Uma linha por par `associada`:

| Campo | Descrição |
|---|---|
| `quadro_a`, `quadro_b`, `dt_s` | par e intervalo real |
| `dx_px_aparente`, `dy_px_aparente` | Δc; `dy` positivo para baixo |
| `modulo_px_aparente`, `direcao_graus_tela` | módulo e direção (0° direita, 90° cima, (−180°, 180°]) |
| `modulo_px_s_aparente` | módulo ÷ `dt_s` |
| `darea_px2_aparente`, `darea_relativa` | Δárea absoluta e relativa à média |
| `dorientacao_graus` | diferença periódica de 180°, em (−90°, 90°] |
| `truncado` | 1 se alguma das duas máscaras toca a borda |

## Comparação entre métodos

`comparacao.json`: para cada quadro com as duas máscaras aceitas, `iou`, `fracao_fora` (da propagada em
relação à quadro a quadro), `area_propagada`, `area_quadro_a_quadro`, com as execuções de origem.

## Resumo

`resumo.json`: número de quadros, cobertura temporal (fração do tempo com máscara utilizável),
lacunas (início, fim, duração em quadros e em segundos, motivo), quebras, estatísticas de |Δc|
(mediana, quartis, com e sem pares truncados), direção média circular e comprimento resultante, Δárea
relativa (mediana e quartis), Δorientação (mediana absoluta) e as limitações declaradas.
