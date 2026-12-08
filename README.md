# Detecção e análise de plumas em vídeo

Video: https://youtu.be/1JvMZ00fw20?si=B6feWyzsl5u0T3uL

Projeto final de **Modelagem Computacional** (UNIFESP, Profa. Raquel Lobosco).

O pipeline detecta plumas de fumaça e vapor em vídeo com YOLO e as segmenta com SAM. Em seguida,
acompanha a forma da pluma ao longo do tempo e compara o seu movimento com o vento do reanálise ERA5.
O enunciado está em [`docs/GUIA_PROJETO.md`](docs/GUIA_PROJETO.md).

> **Regra central**: sem calibração da câmera, toda medida da imagem é **aparente** (px, px², px/s,
> graus), nunca metros ou m/s. O deslocamento na imagem, o vento do ERA5 e uma trajetória de modelo
> físico são grandezas distintas, e uma compatibilidade de direções indica associação, não
> causalidade.

## Perguntas e resultados

| Pergunta | Etapa | Resultado | Relatório |
|---|---|---|---|
| **P1**: o detector encontra plumas, inclusive em condições diferentes, sem falsos positivos em negativos? | 002 | **Piloto.** Com 3 imagens de treino diurnas, o YOLO26n não detectou nenhuma pluma no teste noturno (mAP@0,5 médio 0,02). O pipeline funciona, mas o desempenho é limitado pela falta de dados anotados. | [`p1_20261206.md`](experiments/relatorios/p1_20261206.md) |
| **P2**: a segmentação com o SAM é consistente? | 003 | As 4 máscaras do teste foram aceitas na revisão, com 2,4 % fora da caixa. Elas incluem rastros luminosos e tendas. Sem máscaras de referência, a P2 mede consistência, não exatidão. | [`p2_20261206.md`](experiments/relatorios/p2_20261206.md) |
| **P3**: como área, orientação e centroide variam no tempo? | 004 | Exploratória no `caio-fixo`: 64 máscaras propagadas com SAM 2.1 e revisadas, com cobertura de 100 %. A área varia ~1 % por quadro, e a orientação cai ~20° na segunda metade. A câmera se move nos primeiros ~5 s, o que domina o maior deslocamento. | [`p3_20261206.md`](experiments/relatorios/p3_20261206.md) |
| **P4**: a direção do deslocamento é compatível com o vento do ERA5? | 005 | **Não testável** com os vídeos atuais (falta câmera fixa com azimute, local e horário). O pipeline do ERA5 está pronto e foi validado com dados sintéticos. No meio do vídeo dos fogos, o ERA5 dá vento de 3,6 m s⁻¹ a 100 m vindo de ~69° (ENE), só como contexto em escala de grade. | [`p4_20261206.md`](experiments/relatorios/p4_20261206.md) |

## Pipeline

```
001 Dados ──► 002 Detector YOLO ──► 003 SAM + atributos ──► 004 Análise temporal ──► 005 ERA5
```

1. **Dados** ([`specs/001-dados`](specs/001-dados)):
   - catálogo com ficha e SHA-256 por original;
   - extração de quadros a 2 quadros/s e quase-duplicatas por pHash;
   - divisão treino/validação/teste agrupada por sequência e fixada antes do treino;
   - negativos públicos (FIgLib) no teste.
2. **Detector** ([`specs/002-detector-yolo`](specs/002-detector-yolo)): Ultralytics YOLO26n, 3
   sementes e avaliador próprio com *bootstrap*.
3. **Segmentação** ([`specs/003-segmentacao-sam`](specs/003-segmentacao-sam)):
   - SAM ViT-B com caixas como pedidos;
   - revisão humana (aceita, corrigida ou rejeitada);
   - atributos aparentes: área, largura, altura, razão, centroide, orientação e fração da imagem.
4. **Análise temporal** ([`specs/004-analise-temporal`](specs/004-analise-temporal)):
   - propagação em vídeo com SAM 2.1 *tiny*;
   - associação entre quadros por IoU;
   - `Δc = c(t+1) − c(t)` em px e px/s aparentes;
   - lacunas registradas sem interpolação.
5. **ERA5** ([`specs/005-era5`](specs/005-era5)):
   - pedido versionado a partir da ficha;
   - arquivo conferido e registrado com hash;
   - vento e temperatura no local, por célula mais próxima e interpolação bilinear;
   - comparação de direções com o azimute da câmera.

As decisões de cada etapa, com data, estão em [`CLAUDE.md`](CLAUDE.md) (registro do processo). Os
princípios do projeto estão em [`.specify/memory/constitution.md`](.specify/memory/constitution.md).

## Instalação

Requer Python 3.12 e [uv](https://docs.astral.sh/uv/). Roda em CPU (PyTorch só CPU). O SAM ViT-B
chega a ~3,3 GB de RAM.

```bash
uv sync
uv run pytest -m "not lento"     # testes rápidos
uv run pytest                    # todos, inclusive os que usam os modelos reais
uv run python -m plumas --help
```

Os checkpoints dos modelos ficam fora do git, em `data/external/modelos/`, e são baixados e
conferidos pelo SHA-256:

```bash
uv run python -m plumas sam baixar          # SAM ViT-B (375 MB)
uv run python -m plumas temporal baixar     # SAM 2.1 tiny (156 MB)
```

## Uso (resumo)

Cada etapa tem um roteiro completo no `quickstart.md` da sua spec. Os comandos principais:

```bash
# 001: dados
uv run python -m plumas validar
uv run python -m plumas extrair
uv run python -m plumas deduplicar

# 002: detector (P1)
uv run python -m plumas detector avaliar --versao <versao> --lote-teste teste-v1
uv run python -m plumas relatorio p1

# 003: segmentação (P2)
uv run python -m plumas sam segmentar --referencia teste-v1
uv run python -m plumas sam revisar --execucao <execucao> --revisor <nome>
uv run python -m plumas sam atributos --execucao <execucao>
uv run python -m plumas relatorio p2

# 004: análise temporal (P3)
uv run python -m plumas temporal propagar --partida caio-fixo_f000000 --lote treino-v1
uv run python -m plumas temporal serie --execucao <execucao>
uv run python -m plumas temporal figuras --execucao <execucao>
uv run python -m plumas relatorio p3

# 005: ERA5 (P4)
uv run python -m plumas era5 pedido --original fogos-arena
uv run python -m plumas era5 baixar --pedido <pedido>   # exige conta no CDS: docs/ERA5_CDS.md
uv run python -m plumas era5 contexto --pedido <pedido>
uv run python -m plumas era5 p4 --original fogos-arena
uv run python -m plumas relatorio p4
```

Cada comando grava um registro de execução em `experiments/runs/`. Execuções com o mesmo
identificador nunca são sobrescritas.

## Estrutura

```
docs/                     guia do projeto, base de conhecimento, guia de anotação, passo a passo do ERA5
specs/00X-*/              especificação, plano, pesquisa, contratos e tarefas de cada etapa
configs/                  configurações versionadas (dados, detector, segmentação, temporal, ERA5)
src/plumas/               pacote e CLI (`python -m plumas`)
tests/                    pytest: unit/ e integration/ (marca `lento` para os modelos reais)
media/                    vídeos e imagens de entrada (nunca alterados)
data/raw/                 cópias verificadas dos originais e arquivos ERA5 (imutáveis)
data/metadata/, data/splits/, data/annotations/   fichas, divisões e rótulos
data/masks/, data/atributos/, data/temporal/, data/era5/   máscaras, atributos, séries, ERA5
data/derived/, data/external/   quadros, figuras, checkpoints e downloads regeneráveis (fora do git)
experiments/              modelos treinados, avaliações, registros de execução e relatórios
```

## Reprodutibilidade

- Originais, quadros, máscaras, checkpoints e arquivos ERA5 têm SHA-256 registrado e conferido antes
  do uso.
- A divisão dos dados, os limiares e os critérios foram fixados, com data, antes de qualquer análise.
- Num clone limpo, a extração, a segmentação e a propagação reproduzem os mesmos resultados byte a
  byte (conferido nas etapas 001, 003 e 004).
- Credenciais (como o `~/.cdsapirc` do Copernicus) nunca entram no repositório.

## Limitações principais

- **Dados**: poucos dados anotados (3 imagens de treino na P1), e o único vídeo próprio tem câmera na
  mão e é noturno.
- **Vídeos de terceiros**: autoria e licença desconhecidas. O `caio-fixo` tem o topo da pluma
  cortado e câmera só quase fixa, e por isso a P3 é exploratória.
- **SAM**: as máscaras são propostas revisadas, não verdade de referência. Não há medida de
  exatidão do contorno.
- **ERA5**: representa a escala de grade (~31 km) e não o microambiente local. A P4 exige um vídeo
  com tripé, azimute, local e horário.

## Dados e modelos de terceiros

- **FIgLib / HPWREN** (negativos do teste): Dewangan et al. (2022), *Remote Sensing* 14(4):1007,
  CC BY-NC 4.0. *Data courtesy of HPWREN, University of California San Diego.*
- **Ultralytics YOLO26**: AGPL-3.0.
- **Segment Anything (SAM ViT-B) e SAM 2.1**: checkpoints oficiais da Meta, Apache-2.0.
- **ERA5**: Hersbach et al. (2020), doi:10.1002/qj.3803; conjunto doi:10.24381/cds.adbb2d47, CC-BY
  4.0. Contém informação modificada do Copernicus Climate Change Service.

Mais referências por etapa estão em [`docs/BASE_CONHECIMENTO.md`](docs/BASE_CONHECIMENTO.md).
