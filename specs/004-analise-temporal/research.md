# Pesquisa (Fase 0): Análise temporal e deslocamento aparente

Decisões técnicas da etapa 004. Cada item traz a decisão, a justificativa e as alternativas.

## R1. Modelo de propagação em vídeo

- **Decisão**: **SAM 2.1 *tiny*** (Hiera-T), com o checkpoint oficial da Meta
  `sam2.1_hiera_tiny.pt` (Apache-2.0, cerca de 156 MB), de
  `https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt`. O SHA-256 é gravado
  na configuração no primeiro download e conferido em todo uso, como na etapa 003.
- **Justificativa**:
  - é o menor modelo com memória de vídeo; cabe no disco (~1,1 GB livres em 2026-12-06) e na
    memória (bem abaixo dos ~3,3 GB de pico do SAM ViT-B);
  - 64 quadros de 360 × 360 px em CPU devem levar poucos minutos (SC-007: < 15 min);
  - o checkpoint oficial mantém a origem rastreável, como o ViT-B da etapa 003.
- **Alternativas**:
  - SAM 2.1 *small* ou *base+*: mais precisos, mas 2 a 4 vezes mais lentos em CPU e maiores no disco;
    ficam como troca de configuração se o *tiny* perder a pluma;
  - os pesos convertidos do Ultralytics (`sam2.1_t.pt`): menores, mas sem hash publicado pela Meta;
  - SAM ViT-B quadro a quadro com a mesma caixa repetida: rejeitado pelo grupo (a caixa não acompanha
    a pluma).

## R2. Código do modelo: o Ultralytics já instalado

- **Decisão**: usar a implementação do SAM 2 do Ultralytics 8.4.228 (`build_sam2_t` e a lógica de
  memória do `SAM2VideoPredictor`), já dependência das etapas 002 e 003, sem pacote novo.
- **Conferido em 2026-12-06**:
  - `_load_checkpoint` aceita o formato da Meta (chave `model` aninhada);
  - o construtor só liga as opções do SAM 2.1 (`no_obj_embed_spatial` etc.) se o **nome do arquivo
    contiver `sam2.1`**. O arquivo é gravado com o nome oficial, e um teste `lento` confere a carga sem
    chaves faltando;
  - o `SAM2VideoPredictor` espera uma fonte de vídeo (`dataset.mode == "video"`) e processa os quadros
    na ordem, a partir do quadro com o prompt; aceita caixa (`bboxes`, convertida em dois pontos de
    canto).
- **Fonte dos quadros**: os **64 PNG já extraídos** (spec 001), alimentados por um adaptador fino que
  imita o *dataset* de vídeo (`mode`, `frames`, `frame`). Não se recodifica um vídeo novo: isso
  alteraria os pixels e quebraria a ligação com os hashes dos quadros.
- **Proteções**: as mesmas das etapas 002 e 003 (`YOLO_OFFLINE=1`, `YOLO_AUTOINSTALL=False`,
  `PIL.Image.open` restaurado); o checkpoint é baixado pelo projeto, nunca pelo
  `attempt_download_asset`.
- **Risco**: a chamada depende de nomes internos do Ultralytics. A versão está fixada no `uv.lock`, e
  um teste `lento` confere carga, propagação e determinismo.
- **Alternativas**: o pacote `sam2` da Meta (dependência nova, com extensões CUDA opcionais e
  instalação mais pesada); recodificar os PNG num MP4 sem perdas (mais um artefato, sem ganho).

## R3. Quadro de partida, sentido e taxa

- **Decisão**: partida em `caio-fixo_f000000` (caixa revisada do lote `treino-v1`), propagação só para
  a frente (é o primeiro quadro), nos 64 quadros a 2 quadros/s. O `caio-fixo_f000015` não é usado como
  segunda partida, para que a comparação do FR-006 nesse quadro seja independente.
- **Justificativa**: a série temporal é a da extração da spec 001 (mesmos ids e instantes). Com
  0,5 s entre quadros, a pluma muda pouco de um quadro para o outro, dentro do que a memória do SAM 2
  acompanha.
- **Alternativa**: propagar nos 960 quadros a 30 quadros/s e subamostrar: acompanhamento mais suave,
  mas ~15 vezes mais lento e com quadros que não existem na spec 001. Fica como variante se a revisão
  rejeitar muitas propostas por perda do objeto.

## R4. Propostas propagadas no formato da etapa 003

- **Decisão**: a execução de propagação grava em `data/masks/<execucao>/` a mesma estrutura das
  execuções do SAM (`execucao.json`, `propostas.json`, `mascaras/`, `revisao.yaml`), com a fonte
  `tipo: propagacao`. Cada proposta tem **uma** máscara (sem as 3 hipóteses), o escore de presença do
  objeto e a distância em quadros até a partida. Assim, `sam figuras`, `sam revisar`,
  `sam exportar-cvat`, `sam importar-correcoes` e `sam atributos` funcionam sem mudança de fluxo.
- **Id da execução**: `prop-<sequencia>-<hash8>` do modelo, da configuração, da partida e dos hashes
  dos quadros; uma execução existente nunca é sobrescrita.
- **Pós-processamento**: o mesmo da etapa 003 (fechamento, ilhas < 1 %, preenchimento de buracos),
  para que os atributos sejam comparáveis com as máscaras quadro a quadro.
- **Lacunas**: máscara vazia após o pós-processamento ou objeto ausente (escore de presença ≤ 0) vira
  lacuna com motivo (`mascara_vazia`, `objeto_perdido`).

## R5. Comparação entre métodos (FR-006)

- **Decisão**: nos quadros com máscara quadro a quadro aceita (`caio-fixo` f0 e f15, execução
  `ref-treino-v1-0f8081b0`), calcular IoU, a fração da máscara propagada fora da quadro a quadro e a
  diferença de área. O relatório chama isso de **concordância entre métodos**; nenhum dos dois é
  referência.
- **Observação**: no f0, os dois métodos partem da mesma caixa no mesmo quadro, então a concordância
  ali mede só a diferença entre os modelos; o f15 (15 quadros depois) é o caso informativo.

## R6. Associação entre quadros

- **Decisão**: uma pluma por cena (a coluna escura). Para cada par de quadros consecutivos com máscara
  utilizável, calcular o IoU das máscaras e a distância entre centroides. O par é **associado** se o
  IoU ≥ `iou_minimo` (0,3, fixado na configuração antes de olhar os resultados); abaixo disso, é uma
  **quebra**, e a pluma do quadro seguinte recebe um novo identificador. A distância entre centroides é
  registrada e usada só como desempate se houver mais de uma máscara no quadro (não esperado aqui).
- **Justificativa**: o SAM 2 já mantém a identidade do objeto; a associação explícita existe para
  detectar trocas de objeto e saltos, e não para inventar continuidade. Um IoU de 0,3 tolera a
  variação de forma da fumaça em 0,5 s e rejeita saltos para outro objeto.
- **Alternativa**: ByteTrack ou SORT com filtro de Kalman: desnecessário para um objeto, e as posições
  previstas não poderiam entrar como observação (critério da etapa no roteiro).

## R7. Série temporal, deslocamento e convenções

- **Instante**: `t_s` do manifesto de quadros (spec 001), relativo ao início do vídeo; não há UTC.
- **Deslocamento**: `Δc_t = c_{t+1} − c_t` entre quadros consecutivos **associados**, com
  `Δx` (positivo para a direita) e `Δy` (positivo **para baixo**, eixo da imagem), módulo em px e
  direção em graus pela convenção **"de tela"**: `θ = atan2(−Δy, Δx)`, 0° para a direita, 90° para
  cima, no intervalo (−180°, 180°]. A taxa em px/s divide pelo intervalo real `t_{t+1} − t_t`.
- **Δárea**: absoluta (px²) e relativa (`(A₂ − A₁) / média`), como na estabilidade da etapa 003.
- **Δorientação**: diferença periódica de 180°, reduzida a (−90°, 90°]: de 89° para −89° dá +2°.
- **Marcas**: `truncada` (máscara toca a borda) segue na série e nos pares; o relatório separa as
  estatísticas com e sem pares truncados.
- **Sem preenchimento**: nenhum par atravessa lacuna ou quebra; não há interpolação.

## R8. Figuras e relatório

- **Figuras** (Pillow e Matplotlib, já instalados pelo Ultralytics):
  - trajetória do centroide sobre o quadro de partida, com os pontos ligados só dentro de trechos
    contínuos e as lacunas como interrupções;
  - séries de área, orientação e |Δc| no tempo, com lacunas sem linha;
  - folha de contatos das propostas propagadas (a da etapa 003).
- **Relatório P3**: `plumas relatorio p3` → `experiments/relatorios/p3_<data>.md`, com distribuições
  (mediana e quartis de |Δc|, direção média circular, Δárea relativa), cobertura temporal, lacunas,
  concordância entre métodos e as limitações do FR-013.
- **Versionamento**: série, deslocamentos, associações e comparação ficam versionados em
  `data/temporal/<execucao>/`; as figuras do relatório (poucas e pequenas) em
  `experiments/relatorios/p3_figuras/`; a folha de contatos fica fora do git.

## R9. Recursos

- **Disco**: ~156 MB para o checkpoint, com ~1,1 GB livres; o download confere o espaço antes.
- **Memória**: o *tiny* em CPU com quadros de 1024 px fica bem abaixo do pico do ViT-B; mesmo assim,
  a recomendação de fechar o navegador vale, e o erro de memória sai com mensagem clara.
- **Tempo**: estimativa de 1 a 3 s por quadro no i7-13620H, ou seja, 1 a 3 min para 64 quadros.
