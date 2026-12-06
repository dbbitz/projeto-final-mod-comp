# Pesquisa (Fase 0): Segmentação com SAM e atributos aparentes

Decisões técnicas da etapa 003. Cada item traz a decisão, a justificativa e as alternativas.

## R1. Modelo de segmentação

- **Decisão**: SAM original, **ViT-B**, com o checkpoint oficial da Meta
  `sam_vit_b_01ec64.pth` (Apache-2.0, cerca de 375 MB). Fonte:
  `https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth`. O SHA-256 é registrado na
  configuração no primeiro download e conferido em todo uso.
- **Justificativa**:
  - as lições do protótipo (seleção entre hipóteses, 1 iteração de refinamento, pós-processamento)
    foram medidas com este modelo; trocar de modelo exigiria refazer essas medidas;
  - cabe no disco (1,6 GB livres em 2026-12-06) e na memória (cerca de 1,5 GB em inferência);
  - em CPU, o codificador leva poucos segundos por quadro, o que cumpre o SC-007 (131 quadros em
    menos de 30 min).
- **Alternativas**:
  - SAM 2.1 *tiny* ou *small*: mais rápidos e com propagação em vídeo, mas a US5 foi adiada para a
    etapa 004 e as hipóteses do SAM 2.1 não foram estudadas no protótipo;
  - ViT-H: cerca de 2,5 GB, não cabe no disco;
  - gerador automático de máscaras: excluído pelo FR-009 (lição 3).

## R2. Código do modelo: o Ultralytics já instalado

- **Decisão**: usar a implementação do SAM que vem no Ultralytics 8.4.228 (`build_sam_vit_b`), já
  dependência da etapa 002, sem pacote novo. O codificador de imagem, o codificador de prompts e o
  decodificador de máscaras são chamados diretamente; a máscara do refinamento entra como *logits* de
  256×256 no codificador de prompts, sem passar pelo `_prepare_prompts` do Ultralytics (que redimensiona
  a máscara para o tamanho da imagem).
- **Conferido em 2026-12-06**: o modelo construído sem pesos tem 314 tensores com os mesmos nomes do
  checkpoint da Meta (`image_encoder.*`, `prompt_encoder.*`, `mask_decoder.*`), 93,7 M parâmetros,
  entrada de 1024 px e `mask_input_size` 256×256. A carga do checkpoint oficial é conferida por um teste
  na implementação.
- **Proteções**: as mesmas da etapa 002 (`YOLO_OFFLINE=1`, `YOLO_AUTOINSTALL=False`, `PIL.Image.open`
  restaurado). O checkpoint é baixado pelo próprio projeto, com conferência de espaço e de hash, e nunca
  pelo `attempt_download_asset` do Ultralytics.
- **Alternativas**: o pacote `segment-anything` da Meta (dependência nova, sem manutenção desde 2023);
  a API alto nível `ultralytics.SAM` (não expõe os *logits* de baixa resolução para o refinamento).
- **Licença**: o checkpoint é Apache-2.0; o código que o executa vem do Ultralytics (AGPL-3.0), com a
  mesma ressalva da etapa 002.

## R3. Prompts e hipóteses

- **Decisão**: a caixa (em pixels do quadro original) é o único prompt. O decodificador roda com
  `multimask_output=True` e devolve 3 hipóteses com escores. Pontos automáticos ficam como variante
  configurável (`pontos: nenhum`), testada só no subconjunto de ajuste.
- **Justificativa**: no protótipo, a caixa sozinha levou o IoU de 0,28 para 0,74 (lição 1). Pontos
  automáticos são arriscados em fumaça: o centro da caixa de uma pluma diagonal pode ser céu.

## R4. Critério de seleção da hipótese

- **Decisão**: critério lexicográfico, explícito e registrado, calculado sobre cada hipótese bruta:
  1. descartar hipóteses com cobertura da caixa (área dentro da caixa ÷ área da caixa) abaixo de
     `cobertura_minima` (padrão 0,05) ou acima de `cobertura_maxima` (padrão 0,98, a caixa inteira);
  2. entre as restantes, menor fração da máscara fora da caixa, com tolerância `tol_fora` (padrão 0,02);
  3. empate: menos componentes conexas;
  4. empate: maior escore do SAM.
  Se nenhuma hipótese passar no passo 1, escolhe-se a de maior escore, com a marca `criterio_fallback`.
- **Variantes comparadas no ajuste**: `maior_escore` (linha de base, só para comparação) e o
  lexicográfico com dois ou três valores de `tol_fora`. A escolha final é gravada na configuração com
  data, antes da primeira consulta à avaliação (FR-005, FR-020).
- **Justificativa**: as lições 2, 5 e 8 do protótipo mostram que o maior escore pode ser o céu e que
  fragmentação e vazamento para fora da caixa são os defeitos típicos.

## R5. Refinamento e pós-processamento

- **Refinamento**: 1 iteração. Os *logits* de baixa resolução da hipótese escolhida voltam como
  máscara de entrada, junto com a mesma caixa, com `multimask_output=False` (lição 4: 2 iterações
  encolhem a máscara).
- **Pós-processamento**, nesta ordem, com parâmetros na configuração:
  1. fechamento morfológico com elemento elíptico de raio proporcional à diagonal da caixa
     (`fechamento_frac` 0,01, mínimo 1 px), com borda replicada;
  2. remoção de componentes menores que `ilha_frac` (0,01) da maior componente;
  3. preenchimento de buracos.
  Implementado com OpenCV e SciPy, já presentes no ambiente pelo Ultralytics; passam a ser dependências
  declaradas no `pyproject.toml`.
- **Máscara vazia**: área final menor que `area_minima_px` (padrão 16 px²) recebe a marca `vazia`.

## R6. Determinismo e desempenho

- **Decisão**: CPU, `torch.set_num_threads` fixo (o mesmo da etapa 002), `torch.use_deterministic_algorithms(True)`
  e `torch.inference_mode()`. O embedding de cada quadro é calculado uma vez e serve a todas as caixas
  do quadro. Um teste repete a segmentação e compara as máscaras pixel a pixel (SC-002).
- **Estimativa**: 131 quadros a 2–4 s de codificador por quadro, mais 14 quadros com caixas de
  referência, em cerca de 10 min. A duração real fica no registro.

## R7. Identificador e armazenamento

- **Execução**: `<fonte>-<hash8>`, em que `<fonte>` é a versão do detector ou `ref-<lote>` (caixas de
  referência), e o `hash8` vem do JSON canônico da configuração, do hash do checkpoint e do hash das
  caixas usadas. A mesma combinação reaproveita a execução existente; nada é sobrescrito (FR-002).
- **Versionado** (`data/masks/<execucao>/`): `execucao.json` (registro), `propostas.json` (hipóteses,
  escores, critério, métricas e marcas), `revisao.yaml` (status e histórico), as máscaras finais em
  PNG de 1 bit, as correções importadas e as lacunas. São poucos KB por máscara.
- **Fora do git** (`data/derived/sam/<execucao>/`): as hipóteses e as máscaras intermediárias em PNG,
  regeneráveis porque a segmentação é determinística (FR-006 pede que sejam recuperáveis), e as figuras
  de revisão.

## R8. Fluxo de revisão

- **Decisão**: o status fica num YAML versionado por execução, gerado com todas as propostas como
  `pendente`. O revisor percorre as folhas de contatos e as figuras e troca o status por proposta
  (`aceita`, `corrigida`, `rejeitada` com motivo). O comando `sam revisar` valida o arquivo, grava o
  histórico (revisor, data, status anterior) e mostra o resumo.
- **Correções**: só as propostas marcadas `corrigida` vão ao CVAT. `sam exportar-cvat` gera uma tarefa
  no formato *Segmentation mask 1.1* com as máscaras propostas como pré-anotação. Depois da edição,
  `sam importar-correcoes` lê a exportação e casa cada máscara com a proposta pelo quadro e pela maior
  sobreposição. Casamento ambíguo ou ausente é recusado com o motivo.
- **Justificativa**: aceitar ou rejeitar num YAML com as figuras abertas é o caminho mais rápido
  (SC-006: 60 quadros em menos de 1 h). O CVAT só entra onde há desenho.
- **Alternativa**: revisar tudo no CVAT com atributos por forma. O formato de máscara do CVAT perde os
  atributos, e o COCO exigiria casar IDs por atributos de texto, o que é mais frágil.

## R9. Máscaras de referência

- **Decisão**: tarefas do CVAT com os rótulos `pluma` e `incerto`, exportadas em *Segmentation mask
  1.1* (PNG por quadro com `labelmap.txt`) e importadas como lotes de máscaras versionados em
  `data/annotations/mascaras/<lote>/`, com hash de cada PNG. Pixel coberto por `pluma` e `incerto` vale
  como `incerto`. Três lotes:
  - `mascaras-ajuste-v1`: 10 quadros de treino e validação, de sequências diferentes;
  - `mascaras-avaliacao-v1`: os 14 positivos do teste;
  - `mascaras-dupla-v1`: 5 quadros da avaliação, anotados por outro integrante sem ver o primeiro lote.
  A escolha dos 10 e dos 5 quadros é sorteada com semente fixa e gravada antes da anotação.
- **Regras**: nova seção do `docs/GUIA_ANOTACAO.md`, com o que é `pluma`, quando marcar `incerto` e a
  proibição de olhar as propostas do SAM ao anotar a referência.

## R10. Métricas da P2

- **Com referência**: IoU, precisão e revocação por máscara, sem os pixels `incerto`. Média e IC 95 %
  por *bootstrap* de quadros (n = 1000, semente 42, como na etapa 002). Duas colunas: caixas de
  referência e caixas do detector; na segunda, referência sem caixa conta como máscara vazia (IoU 0).
- **Teto entre anotadores**: IoU entre `mascaras-avaliacao-v1` e `mascaras-dupla-v1` nos 5 quadros,
  sem os pixels `incerto` de qualquer um dos dois.
- **Sem referência**: componentes, fração fora da caixa e fração da imagem, por status de revisão.
- **Estabilidade da área**: para pares de quadros consecutivos da mesma sequência com máscara válida,
  `|A_{t+1} − A_t| / ((A_t + A_{t+1}) / 2)`. Relatar mediana, quartis e número de pares; sequências com
  câmera móvel ficam marcadas.
- **Consultas**: cada avaliação no subconjunto de avaliação é numerada e gravada, como na etapa 002.

## R11. Atributos

- **Decisão**: calculados com NumPy sobre a máscara binária final:
  - área = número de pixels;
  - largura e altura = retângulo alinhado aos eixos;
  - razão = largura ÷ altura;
  - centroide = média de (x, y) dos pixels, com x = coluna + 0,5 e y = linha + 0,5 (centro do pixel);
  - orientação = ½·atan2(2μ₁₁, μ₂₀ − μ₀₂) a partir dos momentos centrais, em graus no intervalo
    (−90°, 90°], medida a partir do eixo x com y para baixo (ângulo positivo gira no sentido horário
    na tela);
  - fração da imagem = área ÷ (largura × altura do quadro).
- **Nomes das colunas** trazem a unidade e o termo aparente, por exemplo `area_px2_aparente`,
  `centroide_x_px_aparente`, `orientacao_graus_aparente`. Um dicionário de colunas (JSON) acompanha a
  tabela com as convenções.
- **Usos permitidos** vêm da validação da spec 001 (`usos_permitidos` da ficha do original).

## R12. Interface

- **Decisão**: subcomandos novos na CLI `plumas`: `sam baixar`, `sam segmentar`, `sam figuras`,
  `sam revisar`, `sam exportar-cvat`, `sam importar-correcoes`, `sam importar-referencias`,
  `sam atributos`, `sam avaliar` e `relatorio p2`. Subpacote `plumas.segmentacao`, o único além de
  `plumas.detector` que importa o PyTorch.
- **Configuração**: `configs/segmentacao.yaml`, com esquema JSON validado.
