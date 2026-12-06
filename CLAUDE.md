# CLAUDE.md

Projeto final de **Modelagem Computacional** (UNIFESP, Profa. Raquel Lobosco): detecção e análise de plumas em vídeo com YOLO, SAM, super-resolução, análise temporal e dados meteorológicos do ERA5.

O guia oficial do projeto está em [`docs/GUIA_PROJETO.md`](docs/GUIA_PROJETO.md) (transcrição do PDF `docs/modelagem_computacional-5.pdf`). Toda decisão deve ser coerente com ele.

## Idioma

Escrever documentação, comentários e mensagens de commit em português, com acentuação correta. Identificadores de código podem ficar em inglês.

## Estrutura do repositório

```
docs/
  modelagem_computacional-5.pdf   # enunciado original
  GUIA_PROJETO.md                 # guia em Markdown (referência principal)
  BASE_CONHECIMENTO.md            # lições do protótipo SAM + referências por etapa
  ROTEIRO.md                      # etapas do projeto → specs do Spec Kit (001–006)
  flame.png                       # figura: modelo de pluma gaussiana
.specify/
  memory/constitution.md          # constituição do projeto (princípios inegociáveis)
  templates/                      # modelos do Spec Kit (spec, plan, tasks)
.claude/skills/                   # comandos /speckit-* do Spec Kit
specs/001-dados/                  # spec, plano, pesquisa, modelo de dados e contratos da etapa 001
specs/002-detector-yolo/ … specs/005-era5/   # specs, planos e tarefas das etapas 002 a 005
media/                            # vídeos e imagens de entrada (nunca alterados)
docs/GUIA_ANOTACAO.md             # regras de anotação no CVAT (FR-018)
src/plumas/                       # pacote e CLI `python -m plumas` (uv run python -m plumas --help)
src/plumas/detector/              # detector YOLO (importa Ultralytics/PyTorch)
src/plumas/segmentacao/           # SAM ViT-B, revisão, atributos e P2 (também importa PyTorch)
pyproject.toml, uv.lock           # dependências fixadas; `uv sync` e `uv run pytest`
configs/                          # configurações YAML versionadas (dados.yaml, detector.yaml, segmentacao.yaml)
data/raw/                         # cópias verificadas dos originais (versionado)
data/metadata/, data/splits/, data/annotations/   # fichas, divisões e rótulos (versionados)
data/derived/, data/external/     # quadros e downloads públicos, regeneráveis (fora do git)
experiments/runs/                 # registros de execução em JSON
experiments/modelos/<versao>/     # pesos, registro e configuração de cada treino (versionado)
experiments/avaliacoes/<versao>/  # consultas ao teste: métricas, caixas, folhas FP/FN, observações
experiments/relatorios/           # relatórios da P1
data/predictions/<versao>/        # previsões do detector por original, para o SAM (versionado)
data/masks/<execucao>/            # propostas do SAM, máscaras, revisão e correções (versionado)
data/annotations/mascaras/        # sorteio e lotes de máscaras de referência da P2 (versionado)
data/atributos/<execucao>/        # atributos aparentes, lacunas e dicionário de colunas (versionado)
data/derived/sam/                 # hipóteses, intermediárias e figuras do SAM (fora do git)
experiments/avaliacoes_sam/<execucao>/  # consultas da P2 (métricas)
src/plumas/temporal/               # associação, série temporal, comparação e figuras da P3 (spec 004)
data/temporal/<execucao>/          # série, associações, deslocamentos, resumo e comparação (versionado)
experiments/relatorios/p3_figuras/ # trajetória do centroide e séries no tempo
src/plumas/era5/                   # pedido, arquivo, contexto meteorológico e P4 (spec 005)
data/era5/                         # pedidos, contexto por pedido e estado da P4 (versionado)
data/raw/era5/                     # arquivos ERA5 baixados (pequenos) e registros com SHA-256 (versionado, imutável)
docs/ERA5_CDS.md                   # passo a passo da conta, licença e chave do CDS
tests/                            # pytest: unit/ e integration/
CLAUDE.md                         # este arquivo: regras e registro do processo
```

Os princípios e portões de qualidade estão formalizados em
[`.specify/memory/constitution.md`](.specify/memory/constitution.md).

Atualize esta seção quando surgirem novas pastas (ex.: `data/`, `src/`, `notebooks/`, `experiments/`).

## Pipeline previsto (seções do guia)

1. **Dados e metadados** (§3) — gravar vídeo próprio; registrar fonte, data/hora (UTC + fuso original), localização e incerteza, câmera, resolução e condições. Incluir negativos (estruturas parecidas com pluma).
2. **Divisão dos dados** (§4) — treino/validação/teste definidos *antes* do treino, agrupados por sequência/local/data. Nunca separar quadros quase idênticos da mesma sequência entre treino e teste.
3. **Pré-processamento e super-resolução** (§5) — registrar cada transformação; manter os originais intactos; comparar com e sem super-resolução.
4. **Detector YOLO** (§6) — registrar versão do modelo/código, resolução de entrada, épocas, sementes e aumento de dados.
5. **Segmentação com SAM** (§7) — usar as caixas do YOLO como prompts; revisar as máscaras; extrair atributos aparentes (área, largura, altura, razão, centroide, orientação, fração da imagem).
6. **Análise temporal** (§8) — associar detecções entre quadros; deslocamento aparente `Δc_t = c_{t+1} − c_t` em pixels; registrar lacunas sem detecção.
7. **ERA5** (§9) — componentes `u`/`v` do vento, temperatura etc.; registrar produto, variáveis, unidades, nível, resolução, período e método de extração.
8. **Reprodutibilidade** (§10) — versionar dados, divisões, configurações, métricas, pesos e previsões.

## Regras de rigor (não violar)

- Sem calibração da câmera, medidas são **aparentes** (pixels ou proporções da imagem), nunca metros ou m/s.
- Distinguir sempre: (i) deslocamento aparente na imagem, (ii) vento do ERA5, (iii) trajetória de modelo físico.
- ERA5 está em escala de grade; não representa o microambiente local. Conferir convenções de sinal de `u`/`v` antes de comparar com o deslocamento.
- Compatibilidade de direções é evidência de associação, não de causalidade.
- Máscaras do SAM são propostas a revisar, não verdade de referência.
- Nunca sobrescrever dados originais.

## Registro do processo

Registrar aqui, em ordem cronológica, as etapas concluídas e as decisões tomadas (com data).

| Data       | Etapa | Descrição |
|------------|-------|-----------|
| 2026-11-16 | Setup | Repositório criado no GitHub (`dbbitz/projeto-final-mod-comp`, privado). Commit inicial com o PDF e a figura. |
| 2026-11-16 | Docs  | Arquivos movidos para `docs/`. Criados `docs/GUIA_PROJETO.md` (transcrição do PDF) e este `CLAUDE.md`. |
| 2026-11-16 | Constituição | Ratificada a constituição v1.0.0 (`.specify/memory/constitution.md`) com 7 princípios derivados do guia. |
| 2026-11-16 | Referências | Criado `docs/BASE_CONHECIMENTO.md`: lições do protótipo `../modelagem_comp/sam-pluma-fumaca` (SAM com caixa + pontos; C4 escolhida) e referências (D-Fire, FIgLib, SMOKE5K, SAM/SAM 2, Real-ESRGAN, SORT/ByteTrack, ERA5, Turner). Convenção u/v do ERA5 conferida. |
| 2026-11-16 | Roteiro | Criado `docs/ROTEIRO.md`: Etapa 0 (decisões + vídeo) e specs 001 Dados → 002 YOLO → 003 SAM → 004 Temporal → 005 ERA5 (+ 006 SR opcional), com escopo, critérios de aceite e prompt para `/speckit-specify`. |
| 2026-11-16 | Decisão §1 | **Definição de pluma**: qualquer emissão *visível* de gases ou fumaça a partir de uma fonte (chaminé, queimada, veículo, torre de resfriamento, escape industrial etc.), incluindo vapor condensado e fumaça escura, branca ou translúcida. Classe única `pluma` no detector; o tipo visual fica como atributo de análise. Gases invisíveis não são detectáveis em RGB. Negativos: nuvens, neblina, névoa seca, poeira levantada, reflexos e céu claro. |
| 2026-11-16 | Decisão §2 | **Perguntas de pesquisa**: adotadas P1 (detector por tipo de pluma e condição, com falsos positivos em negativos), P2 (consistência da segmentação SAM), P3 (variação temporal de área, orientação e centroide) e P4 (compatibilidade da direção do deslocamento com o vento do ERA5). P5 (super-resolução) só entra se as plumas no teste forem pequenas, critério a definir na spec 001. Métricas de cada uma em `docs/ROTEIRO.md`. |
| 2026-12-01 | Achados `media/` | Inspecionados 2 vídeos e 4 imagens (amostra de 9 quadros por vídeo). Não encontradas data nem localização nos metadados dos vídeos; autoria desconhecida. Dois vídeos e o `.avif` aparentam ser do mesmo incêndio (Caio): manter no mesmo grupo. Nenhum entra no teste até confirmar autoria. `video-fabrica-caio.mp4` serve de piloto temporal. Detalhes em `docs/ROTEIRO.md` (Etapa 0). |
| 2026-12-01 | Spec 001 | Criada `specs/001-dados/spec.md` (rascunho). **Padrões propostos, a confirmar pelo grupo**: 2 quadros/s; pHash com Hamming ≤ 6; treino/validação 80/20 por grupos e teste só com material próprio; CVAT + YOLO; registro em YAML/JSON; pluma pequena < 32 px (menor lado, entrada de 640 px), com P5 se ≥ 20 % das caixas do teste. |
| 2026-12-05 | Material próprio | Adicionados `media/video-fogos.MP4` (fogos de artifício, 2023-02-12 01:07 UTC, Neo Química Arena, SP; 6,7 s, câmera na mão, fumaça sem contorno definido) → teste da P1, mas **não cumpre o §3.1**. Uma foto de nuvem de tempestade (`pluma-registrada.jpg`) foi avaliada e descartada a pedido do grupo, por não conter pluma. Detalhes em `docs/ROTEIRO.md` (Etapa 0). |
| 2026-12-05 | Decisão §3.1 | O grupo adotou `media/video-fogos.MP4` como o vídeo próprio, apesar das limitações. Ele entra no teste da P1, mas fica **bloqueado para P3/P4** (FR-005: câmera na mão, sem azimute). A P3 segue com `video-fabrica-caio.mp4` como piloto; a P4 fica sem vídeo elegível até haver um vídeo com câmera fixa e azimute. |
| 2026-12-05 | Clarify 001 | `/speckit-clarify` na spec 001 (4 perguntas): (1) negativos **públicos** podem entrar no teste, marcados como não próprios, com falsos positivos informados por origem; positivos do teste só próprios; (2) plumas fundidas recebem **uma caixa** com atributo `fundida`; fonte `pirotecnia` adicionada; (3) nenhum arquivo de `media/` além de `video-fogos.MP4` é do grupo; (4) padrões propostos **confirmados** (2 quadros/s, pHash ≤ 6, 80/20, CVAT + YOLO, YAML/JSON, critério de pluma pequena e P5). |
| 2026-12-05 | Plano 001 | Criados `plan.md`, `research.md`, `data-model.md`, `quickstart.md` e `contracts/` em `specs/001-dados/`. Stack: Python 3.12 + uv, PyAV (sem `ffmpeg` no sistema), ImageHash, jsonschema; CLI `python -m plumas`. **Negativos do teste**: 50 quadros do FIgLib (10 sequências, ≥ 10 min antes da pluma visível; CC BY-NC 4.0, atribuição obrigatória). D-Fire (CC0) só no treino, sem as imagens `PublicDataset*`. **Conflito apontado**: `caio-fixo` (topo cortado) é bloqueado para a P3 pelo FR-005, então seu uso como piloto passa a ser exploratório. |
| 2026-12-06 | Implementação 001 | `/speckit-implement`: 46 de 56 tarefas concluídas (US6 opcional não iniciada). Pacote `plumas` (CLI `python -m plumas`) com catalogar, validar, extrair, deduplicar, negativos-publicos, dividir, anotacao e p5; 56 testes passando. 7 originais catalogados em `data/raw/` (`media/` intacto) e 131 quadros extraídos, de forma reprodutível. pHash: 258 pares com d ≤ 6, todos dentro da mesma sequência; 62 quadros redundantes. **Divisão v1 provisória**: treino = `caio-*` + `prototipo-*`, validação = `navio`, teste = `fogos-arena` (desvio −0,13 de 80/20). Criado `docs/GUIA_ANOTACAO.md`. **Pendentes (julgamento humano)**: conferir o limiar do pHash (T037), escolher e revisar os 50 negativos do FIgLib (T038–T039) e finalizar a divisão (T040). |
| 2026-12-06 | Negativos e limiar | Pré-seleção de 50 negativos do FIgLib (10 sequências: 3 noturnas, 4 com nuvens, 3 com névoa/céu claro; `Holyflareup` trocada por `69bravo` por risco de fumaça residual). **Aprovados pelo grupo** com base na pré-revisão visual (25 nuvem, 15 névoa seca, 10 céu claro); `bh-s` e `MonteFire` têm névoa regional, classificada como névoa seca. **Limiar de pHash 6 confirmado** pela folha de contatos (301 pares, todos na mesma sequência). Divisão v1 provisória sem pendências: teste = `fogos-arena` + 10 sequências de negativos (11 grupos). |
| 2026-12-06 | **Divisão final** | `data/splits/divisao_v1.yaml` **finalizada** (semente 42, imutável; mudanças só em nova versão com justificativa, FR-015). Treino: `caio-*`, `prototipo-*`; validação: `navio`; teste: `fogos-arena` + 50 negativos do FIgLib. Verificação de vazamento vazia. Libera o treino da etapa 002. |
| 2026-12-06 | **Etapa 001 concluída** | Quickstart refeito do zero num clone limpo (T055): `uv sync` + 56 testes ok; recatalogação com os mesmos SHA-256 e campos automáticos; 131 quadros idênticos aos versionados; 50 negativos rebaixados com hashes conferidos; 301 pares de pHash iguais; **divisão v1 reproduzida byte a byte**. Ajuste: `negativos_publicos.yaml` passa a ser gravado sempre no mesmo formato. Licenças do D-Fire e do FIgLib registradas em `docs/BASE_CONHECIMENTO.md`. 53 de 56 tarefas; US6 (D-Fire no treino) opcional e não iniciada. **Pendente para a P5**: anotar o lote de teste no CVAT (`docs/GUIA_ANOTACAO.md`). |
| 2026-12-06 | Spec e plano 002 | `specs/002-detector-yolo/`: spec com 5 clarificações (D-Fire como comparação em duas fases, `smoke` → `pluma` e `fire` descartado, recorte de 1.000 imagens, 3 sementes no projeto e no ajuste) e plano. **Escolhas**: Ultralytics 8.4.228 com **YOLO26n** (AGPL-3.0), PyTorch só CPU; 640 px; mosaico e inversão vertical desligados; limiar 0,25 e última época fixados antes do teste; avaliador próprio com *bootstrap*; divisão v2 herda os subconjuntos da v1. **Achados do ambiente**: RTX 4050 sem driver ativo e só 3,1 GB livres em disco (risco para o zip do D-Fire). |
| 2026-12-06 | Implementação 002 (código) | `/speckit-implement`: 32 de 46 tarefas; 104 testes passando (inclusive treinos curtos sintéticos). Comandos `detector montar/treinar/avaliar/inspecionar/prever`, `dfire baixar/recortar`, `dividir --herdar` e `relatorio p1`. **Achados**: o `model.val()` do YOLO26 avalia previsões diferentes das do `predict`, então o avaliador próprio é conferido contra `match_predictions` + `ap_per_class` (R7); o Ultralytics troca o `PIL.Image.open` global e tenta `pip install` sozinho, o que foi neutralizado em `carregar_yolo()`; figuras por quadro ficam fora do git. **Pendentes**: anotação no CVAT (T017) e espaço para o zip do D-Fire (T034; 1,6 GB livres). |
| 2026-12-06 | Spec e plano 003 | `specs/003-segmentacao-sam/`: spec com 4 clarificações (P2 com caixas de referência e do detector lado a lado; segmentar e revisar os 131 quadros; referência 14 + 10 quadros, 5 em dobro como teto entre anotadores; propagação em vídeo adiada para a 004) e plano. **Escolhas**: SAM ViT-B (checkpoint oficial da Meta, Apache-2.0) executado pelo Ultralytics já instalado, sem dependência nova; critério lexicográfico de seleção fixado no ajuste; revisão em YAML versionado e correções pelo CVAT (*Segmentation mask 1.1*). |
| 2026-12-06 | Implementação 003 (código) | `/speckit-implement`: comandos `sam` (baixar, segmentar, figuras, revisar, exportar-cvat, importar-correcoes, importar-referencias, atributos, avaliar) e `relatorio p2`; 146 testes passando com um segmentador falso. **Decisões**: a P2 usa as máscaras automáticas (união das propostas por quadro), e a revisão é informada à parte; o CVAT exporta uma classe por pixel, então `incerto` é desenhado por cima de `pluma` (`docs/GUIA_ANOTACAO.md` §9); um quadro com referência e sem caixa do detector conta como IoU 0. Corrigido um defeito da 002: `IntegridadeViolada` chamada com um só argumento. **Checkpoint baixado e conferido (T010); o teste com o SAM real passa. **Pendentes**: segmentação real, revisão e anotação das referências. |
| 2026-12-06 | Decisão P2 (versão reduzida) | Sorteio das referências gravado (`data/annotations/mascaras/sorteio.yaml`, semente 42). Para reduzir o trabalho manual (~2 h → ~1 h), o grupo decidiu anotar **só os 14 quadros da avaliação** (`fogos-arena`); o ajuste (10) e a dupla (5) foram cancelados. **Consequências**: critério lexicográfico com os valores padrão da R4 fixado de antemão (`selecao.fixado_em: 2026-12-06`), sem comparar variantes; teto entre anotadores não medido, declarado como limitação no relatório P2. Spec (FR-019a, FR-020), tarefas T037–T039 e `docs/GUIA_ANOTACAO.md` §9 atualizados. |
| 2026-12-06 | Decisão P2 (sem referências) | Revendo a versão reduzida no mesmo dia, o grupo decidiu **não anotar máscaras de referência**. A P2 passa a avaliar a **consistência** da segmentação (proporções da revisão, componentes, fração fora da caixa e estabilidade da área entre quadros), e não a exatidão do contorno: IoU, precisão, revocação e teto entre anotadores não são medidos, e o relatório P2 declara essa limitação. O guia (§7) só exige a revisão das máscaras. O critério lexicográfico continua fixado em 2026-12-06. `sam avaliar` aceita a falta de referências (`--referencia` opcional). FR-019/FR-019a suspensos; T037–T039 cancelados; o sorteio fica como registro. |
| 2026-12-06 | Anotação das caixas (parcial) | O grupo anotou no CVAT só alguns quadros por sequência (quadros quase idênticos) e sem a tag `revisado`. Criada a opção `anotacao importar --revisao-implicita`: quadro com caixa conta como revisado; negativo do FIgLib já aprovado conta como negativo revisado; quadro sem caixa fica **não anotado** (não vira negativo). A regra e os quadros afetados ficam gravados no `atributos.json` de cada lote. **Lotes**: `treino-v1` = 3 quadros (`caio-fixo` f0 e f15, `prototipo-2` f0; `caio-fixo_f000045` excluído porque a caixa não cobria as plumas principais); `validacao-v1` = 1 (`navio`; falta a pequena pluma da popa); `teste-v1` = 4 positivos (`fogos-arena` f0–f45) + 50 negativos. **Limitação**: treino com 3 imagens e teste com 4 positivos; P1 com intervalos muito largos. Atributo `fonte` inconsistente em `caio-fixo` (`incendio` e `industrial`). |
| 2026-12-06 | Treino piloto (T018) | Por decisão do grupo de treinar com os lotes como estão, `minimo_quadros_revisados` em `configs/detector.yaml` caiu de 20 para 4 (o FR-006 remete ao mínimo da configuração). Conjunto `c-1f78d986`: treino 3 quadros, validação 1, 51 não revisados excluídos, sem vazamento do teste. Treino `projeto` com as sementes 42, 43 e 44. Resultado é **piloto**: com 3 imagens, a P1 não permite conclusões sobre o desempenho do detector. |
| 2026-12-06 | P1 piloto (T024) | 3 versões treinadas (`projeto-s42-94787451`, `projeto-s43-cd34c2b2`, `projeto-s44-454fdd7c`; ~1 min cada; mAP@0,5 de validação = 1,0 no único quadro, ou seja, memorização). Consulta 1 ao `teste-v1` de cada: **nenhuma pluma detectada** no limiar 0,25 (precisão, revocação e F1 = 0 nas três); mAP@0,5 médio 0,021 [0,016–0,024]; FP nos 50 negativos 0,207 [0,040–0,480], com grande variação entre sementes. Relatório `experiments/relatorios/p1_20261206.md`. **Leitura**: com 3 imagens de treino diurnas (incêndio) e teste noturno (pirotecnia), o detector não generaliza; o resultado mostra o pipeline funcionando, não o desempenho possível. Observação: o aviso automático diz que os negativos do FIgLib são "diurnos", mas 3 das 10 sequências são noturnas. |
| 2026-12-06 | SAM: segmentação e revisão | Segmentação com as caixas de referência (`ref-treino-v1-0f8081b0`, `ref-validacao-v1-f5845453`, `ref-teste-v1-d522ee34`): 8 propostas, nenhum alerta; foi preciso fechar o Chrome por falta de memória (o SAM chega a ~3 GB). **Revisão**: 8 de 8 aceitas (revisor daniel, seguindo a pré-revisão sugerida pelo Claude). Nos fogos, a hipótese escolhida preenche quase a caixa e inclui rastros luminosos e tendas (aceita com nota); no `caio-fixo`, a pluma cinza fica fora porque a caixa não a inclui. Atributos extraídos (8 linhas, 50 lacunas dos negativos). Quadros não anotados passaram a entrar nas lacunas com o motivo `nao_anotado` (SC-009). |
| 2026-12-06 | P2 (consulta 1) | Consulta 1 na execução `ref-teste-v1-d522ee34` (caixas de referência; sem coluna do detector, que não detectou nada na P1). Relatório `experiments/relatorios/p2_20261206.md`: 4 de 4 propostas aceitas; 1,5 componente em média; 2,4 % da máscara fora da caixa; máscara ocupa 67 % da imagem; variação relativa da área entre quadros consecutivos com mediana 0,134 [Q1 0,096, Q3 0,197] em 3 pares (câmera móvel). **Limitações não automáticas**: só 4 quadros de um vídeo; as máscaras aceitas incluem rastros luminosos e tendas; a revisão seguiu a pré-revisão do Claude. |
| 2026-12-06 | **Etapa 003 concluída** | Conferências finais: num clone limpo, os 131 quadros reextraídos são idênticos e as três execuções `ref-*` reproduzem o mesmo id e as mesmas máscaras byte a byte (SC-002). Os 154 testes passam, inclusive os lentos e o do SAM real; `uv lock --check` ok; checkpoint conferido. SC-007 estimado em ~10 min para 131 quadros (~5 s por caixa), não medido. **P2 em uma linha**: com as caixas de referência, o SAM respeita a caixa (2,4 % fora) e as 4 máscaras do teste foram aceitas, mas elas incluem rastros luminosos e tendas, e a área varia ~13 % entre quadros com câmera na mão; sem referências, não há medida de exatidão. **Pendências**: coluna do detector na P2 (depende de um detector que detecte); T040 parcial; T041 da 002 (escolha de versão) em aberto; o SAM exige ~3,3 GB livres (fechar o Chrome). |
| 2026-12-06 | Spec e plano 004 | `specs/004-analise-temporal/`: **decisões do grupo**: vídeo `caio-fixo` em caráter exploratório (desvio do FR-005 da 001, justificado no plano) e máscaras por propagação em vídeo a partir da caixa de f0, revisadas como na 003. **Escolhas**: SAM 2.1 *tiny* (checkpoint oficial da Meta, Apache-2.0, ~156 MB) pelo Ultralytics já instalado, alimentado pelos 64 PNG da spec 001; só a coluna escura é acompanhada; associação por IoU ≥ 0,3; direção de Δc na convenção de tela (0° direita, 90° cima); Δorientação periódica de 180°. |
| 2026-12-06 | Implementação 004 | `/speckit-implement`: comandos `temporal {baixar,propagar,comparar,serie,figuras}` e `relatorio p3`; propagação com SAM 2.1 *tiny* gravada no formato das execuções da 003 (revisão, figuras e atributos reaproveitados). **Propagação real** `prop-caio-fixo-2d216917`, partindo da caixa de `caio-fixo_f000000` (`treino-v1`): 64 propostas, 0 lacunas, 2,9 min, pico de 1,3 GB (o Chrome pode ficar aberto). **Revisão**: 64 de 64 aceitas (revisor daniel, seguindo a pré-revisão do Claude); a máscara segue a coluna escura e a pluma cinza fica fora, com fronteira incerta em f900–f945. Concordância com o SAM ViT-B por quadro: IoU 0,92 (f0) e 0,95 (f15). |
| 2026-12-06 | **Etapa 004 concluída** | Série de 64 quadros: cobertura 100 %, 0 lacunas, 0 quebras (IoU consecutivo mediano 0,93); \|Δc\| mediano 1,7 px por par (3,4 px/s aparentes); área varia ~1 % por par e orientação ~0,6°. Relatório `experiments/relatorios/p3_20261206.md`. **Achado**: o fundo mostra que a **câmera se move nos primeiros ~5 s** (−15 px em x de f0 para f15), o que explica o maior \|Δc\| e o primeiro trecho da trajetória; a câmera não foi compensada (observação manual no relatório). 62 de 64 máscaras tocam o topo (topo cortado). **P3 em uma linha**: no `caio-fixo`, exploratório, a pluma escura muda pouco entre quadros, e na segunda metade a orientação cai ~20° (topo inclinando para a esquerda); as medidas são aparentes e misturam o movimento inicial da câmera. **Reprodutibilidade**: num clone limpo, a propagação reproduz o mesmo id e as mesmas máscaras byte a byte (SC-002); 170 testes passam, inclusive os lentos. **Pendências**: compensar o movimento da câmera (opcional); a P4 continua sem vídeo elegível. |
| 2026-12-06 | Spec 005 | `specs/005-era5/`. **Decisões do grupo**: nenhum vídeo permite a P4 (`caio-fixo` sem data, local e azimute; `fogos-arena` com câmera na mão, sem azimute e sem série). O ERA5 será montado por inteiro para o local e a hora do `fogos-arena` como **contexto meteorológico**, e a comparação de direções será validada só com dados sintéticos, com a P4 declarada **não testável**. Ainda não há conta no CDS: os testes usam um arquivo sintético, e o download real fica para depois, com o passo a passo da chave. **Padrões propostos**: níveis únicos `u10`/`v10`/`u100`/`v100`/`t2m` + relevo do modelo, ±0,5°, 22:00–05:00 UTC; célula mais próxima e bilinear; limiar de 45°, |Δx| ≥ 1 px e calmaria < 0,5 m s⁻¹. |
| 2026-12-06 | Plano 005 | `specs/005-era5/`: plano, pesquisa (R1–R9), modelo de dados, contratos e quickstart. **Escolhas**: subpacote `plumas.era5`, sem PyTorch; dependências novas `netCDF4` 1.7.5.1.post1 e `cdsapi` 0.7.7 (mínima exigida pelo CDS); `~/.cdsapirc` com *personal access token*, fora do repositório; licença do conjunto aceita à mão na página do CDS (CC-BY 4.0); arquivo bruto pequeno versionado em `data/raw/era5/` com SHA-256; leitura tolerante (`valid_time`/`time`, longitude 0–360, zip); direção calculada depois de interpolar `u`/`v`; efeito de ±60 s do horário medido nas pontas; P4 por lado (Δx > 0 → azimute + 90°) e elegibilidade por `usos_permitidos` da spec 001. |
| 2026-12-06 | Implementação 005 | `/speckit-implement`: comandos `era5 {pedido,baixar,registrar,contexto,p4}` e `relatorio p4`; dependências `netCDF4` e `cdsapi`; 210 testes passando, todos do ERA5 com NetCDF sintético e cliente CDS falso (sem rede). **Pedido** `fogos-arena-d9fc4fd6`: área `[-23.0, -47.0, -24.25, -45.75]` (6 × 6 células, arredondada para fora; a pesquisa dizia 5 × 5 por engano), 8 horas (2023-02-11 22:00 a 2023-02-12 05:00 UTC), variáveis `u10`, `v10`, `u100`, `v100`, `t2m`, `z`; o `caio-fixo` é recusado (sem local nem horário). **P4 não testável** nos dois originais: `fogos-arena` (câmera na mão, azimute desconhecido, sem série) e `caio-fixo` (pluma cortada, sem horário, local e azimute). Relatório `experiments/relatorios/p4_20261206.md`, com o contexto pendente do download. Limiares da P4 fixados em 2026-12-06 (45°, 1 px, 0,5 m s⁻¹, vento a 100 m). **Pendências**: criar a conta no CDS e seguir `docs/ERA5_CDS.md` (download, contexto e relatório reais, T025). |

### Decisões em aberto

- [x] Definir o que será considerado "pluma" e quais variações visuais entram no escopo (§1). → ver registro de 2026-11-16 e `docs/ROTEIRO.md` (Etapa 0).
- [x] Escolher as perguntas de pesquisa (§2). → P1–P4 adotadas, P5 condicional; ver `docs/ROTEIRO.md` (Etapa 0).
- [x] Gravar e documentar o vídeo próprio (§3.1). → `media/video-fogos.MP4`, adotado com limitações (registro de 2026-12-05).
- [x] Escolher a versão do YOLO e do SAM. → YOLO: Ultralytics 8.4.228 + YOLO26n (plano 002); SAM ViT-B, checkpoint `sam_vit_b_01ec64.pth` (plano 003), ambos em 2026-12-06.
- [x] Definir a ferramenta de anotação e o formato dos rótulos. → CVAT + YOLO, confirmado em 2026-12-05 (spec 001).
- [x] Definir o produto ERA5 (níveis únicos vs. níveis de pressão) e o método de associação (célula mais próxima vs. interpolação). → níveis únicos (`u10`/`v10`/`u100`/`v100`/`t2m` + relevo); célula mais próxima e bilinear lado a lado (plano 005, 2026-12-06).
- [x] Definir como registrar experimentos (ex.: planilha, MLflow, arquivos YAML/JSON versionados). → YAML/JSON versionados, confirmado em 2026-12-05 (spec 001).
- [x] Confirmar a autoria e a origem dos arquivos de `media/`. → só `video-fogos.MP4` é do grupo; os demais são de terceiros (2026-12-05). A origem exata dos de terceiros segue desconhecida.
- [ ] Registrar o prazo de entrega.

<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current plan:
[`specs/005-era5/plan.md`](specs/005-era5/plan.md)
<!-- SPECKIT END -->
