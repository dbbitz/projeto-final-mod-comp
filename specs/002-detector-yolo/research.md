# Pesquisa (Fase 0): Detector YOLO

**Feature**: `002-detector-yolo` | **Data**: 2026-12-06 | **Spec**: [spec.md](spec.md)

Cada item segue o formato Decisão / Justificativa / Alternativas. Nenhum item fica como
"NEEDS CLARIFICATION". Versões conferidas no PyPI e no GitHub em 2026-12-06.

---

## R1. Pacote e modelo base

- **Decisão**: Ultralytics **8.4.228** (fixado no `uv.lock`), modelo base **YOLO26n** (`yolo26n.pt`,
  release `v8.4.0` de `ultralytics/assets`), pré-treinado no COCO. O hash SHA-256 dos pesos iniciais
  fica no registro de cada treino.
- **Justificativa**: o guia pede YOLO (§6). O YOLO26 é a geração atual do pacote, pensada para
  processador e borda, e a variante *nano* (~2,4 M parâmetros) é a única viável para 7 treinos sem
  GPU (R3). O YOLO26 dispensa a supressão de não máximos (NMS) na inferência; o modo usado fica
  registrado na configuração, como pede o caso-limite da spec.
- **Licença**: AGPL-3.0. O uso acadêmico num repositório privado é permitido. Se o código for
  publicado, ele herda a AGPL. Isso fica registrado em `docs/BASE_CONHECIMENTO.md`.
- **Proteções (achadas na implementação, 2026-12-06)**: o subpacote `plumas.detector` define
  `YOLO_OFFLINE=1` (sem eventos de uso nem downloads de pesos) e `YOLO_AUTOINSTALL=False` (sem
  `pip install` automático) antes de importar o Ultralytics. O pacote troca o `PIL.Image.open` do
  processo inteiro por uma versão que, diante de imagem ilegível, tenta instalar o `pi-heif`;
  `carregar_yolo()` desfaz a troca. No primeiro treino o pacote baixou a fonte `Arial.ttf` de
  ultralytics.com (download público, sem envio de dados do projeto); ela fica em
  `~/.config/Ultralytics/`.
- **Alternativas**: YOLO11n (maduro e bem documentado; fica como plano B se o YOLO26n mostrar
  problema na primeira execução, com troca registrada antes de qualquer consulta ao teste); YOLOv8n
  (mais antigo, sem vantagem); modelos *small* (3 a 4 vezes mais lentos no processador).

## R2. PyTorch e espaço em disco

- **Decisão**: PyTorch 2.15.0 e torchvision 0.29.2 **só CPU**, instalados do índice
  `https://download.pytorch.org/whl/cpu` declarado no `pyproject.toml` (`[tool.uv.index]` com
  `explicit = true`).
- **Justificativa**: o disco tem **3,1 GB livres** (conferido em 2026-12-06). As rodas com CUDA
  passam de 2,5 GB com as bibliotecas da NVIDIA; as rodas só CPU têm cerca de 200 MB.
- **GPU**: a estação tem uma **RTX 4050 Mobile**, mas o driver da NVIDIA não está ativo
  (`nvidia-smi` falha). Usá-la exigiria ativar o driver e liberar ~3 GB de disco. O plano não
  depende da GPU. Se ela for ativada depois, o ambiente muda e entra no registro; comparações de
  reprodutibilidade (SC-002) só valem dentro do mesmo ambiente.
- **Alternativas**: rodas CUDA (sem espaço); Colab (dados e pesos fora do repositório, ambiente não
  controlado; fica como contingência se o SC-007 falhar).

## R3. Hiperparâmetros e orçamento de tempo

- **Decisão** (`configs/detector.yaml`):

  | Parâmetro | Só projeto / ajuste | Fase D-Fire |
  |---|---|---|
  | `imgsz` | 640 | 640 |
  | épocas | 100 | 30 |
  | lote | 16 | 16 |
  | otimizador | SGD, `lr0` 0,01, `momentum` 0,937 | idem |
  | `patience` | desligado (última época, FR-009) | idem |
  | sementes | 42, 43, 44 | 42 |
  | `workers` | 0 (determinismo) | 0 |

- **Justificativa**: 640 px coincide com o critério da P5 (spec 001). Estimativa no i7-13620H (16
  linhas de execução): ~3 imagens/s no treino do *nano*. Só projeto: 54 quadros × 100 épocas ≈ 30 min
  por semente. Fase D-Fire: ~800 imagens × 30 épocas ≈ 2,2 h. O total (7 treinos) é de ~5,5 h, dentro
  do SC-007. A primeira execução mede o tempo real; se a fase D-Fire passar de 4 h, as épocas dela
  caem para 20 antes de qualquer consulta ao teste, com a mudança registrada.
- **Alternativas**: `patience` com parada antecipada (exige validação confiável, que a v1 não tem);
  mais épocas no D-Fire (estoura o orçamento).

## R4. Aumento de dados plausível (FR-003, FR-022)

- **Decisão**: `hsv_h` 0,015, `hsv_s` 0,5, `hsv_v` 0,4, `translate` 0,1, `scale` 0,3, `fliplr` 0,5.
  Desligados: `mosaic` 0, `mixup` 0, `cutmix` 0, `copy_paste` 0, `degrees` 0, `shear` 0,
  `perspective` 0, `flipud` 0.
- **Justificativa**: o mosaico e a mistura de imagens criam cenas impossíveis (quatro céus num
  quadro); a pluma sobe por empuxo, então inverter o eixo vertical é implausível. O espelhamento
  horizontal é plausível para a detecção, mas inverte a direção aparente: as imagens aumentadas
  existem só na memória durante o treino e nunca são gravadas (FR-022).
- **Alternativas**: padrões do Ultralytics (mosaico 1,0 e escala 0,5; violam o FR-003).

## R5. Determinismo (SC-002)

- **Decisão**: `seed` por treino, `deterministic=True`, `workers=0`, número de linhas de execução do
  PyTorch fixado (`torch.set_num_threads(8)`) e registrado. A reprodutibilidade é testada repetindo
  um treino curto (5 épocas) e comparando as métricas de validação.
- **Justificativa**: no processador, com carregamento em processo único e operações determinísticas,
  o treino tende a ser repetível. Se não for, a diferença observada é documentada (SC-002).
- **Alternativas**: aceitar a variação e só reportar (perde a verificação do SC-002).

## R6. Limiar de confiança e época final (FR-009)

- **Decisão**: limiar de confiança **0,25** e pesos da **última época** para todas as configurações,
  fixados agora, antes de qualquer treino. As métricas sem limiar (mAP) usam previsões com escore
  ≥ 0,001. Na divisão v2, a validação (navio + ~200 imagens do D-Fire) é usada só para relatar, como
  análise de sensibilidade, o limiar de maior F1 de cada configuração; ele não muda as métricas do teste.
- **Justificativa**: a comparação entre as configurações (FR-017) exige a mesma regra para as duas.
  Escolher o limiar por configuração na validação favoreceria a configuração cuja validação se parece
  mais com ela (as imagens do D-Fire na validação). Fixar a regra antes elimina essa escolha.
- **Alternativas**: limiar por F1 na validação da v2 (permitido pelo FR-009, mas enviesado a favor
  do D-Fire + ajuste); melhor época na validação (idem).

## R7. Avaliação, métricas e incerteza (FR-007 a FR-011)

- **Decisão**: avaliador próprio em `src/plumas/avaliacao.py`:
  - pareamento guloso por escore com IoU ≥ 0,5 (uma referência por previsão);
  - AP com interpolação de 101 pontos (COCO); mAP@0,5:0,95 com limiares de 0,50 a 0,95 em passos
    de 0,05;
  - precisão e revocação no limiar 0,25;
  - negativos: taxa de quadros com ≥ 1 detecção e média de detecções, por tipo e origem;
  - estratos por `tipo_visual`, `fundida`, iluminação e câmera estável; estrato com < 5 quadros é
    marcado como descritivo;
  - incerteza: *bootstrap* de quadros (1.000 reamostragens, semente 42), intervalo de 95 % por
    percentis;
  - sementes: média e amplitude (FR-027); diferença entre configurações menor que a amplitude entre
    sementes é "inconclusiva".
- **Conferência**: um teste compara, sobre as mesmas previsões do `predict`, o pareamento e o AP do
  avaliador próprio com `DetectionValidator.match_predictions` e `ap_per_class` do Ultralytics
  (diferença ≤ 0,01 em mAP@0,5 e mAP@0,5:0,95).
- **Achado (2026-12-06)**: o `model.val()` não serve de referência direta. No YOLO26 ele avalia
  previsões sem supressão de caixas sobrepostas e sem recorte à imagem, ao contrário do `predict`; com
  lotes retangulares e entrada de 64 px, o mAP@0,5 caiu de 0,80 para 0,11 no conjunto sintético. O
  avaliador usa as saídas do `predict`, que são as mesmas entregues ao SAM (etapa 003).
- **Justificativa**: o `model.val()` não estratifica por atributos do `atributos.json`, não mede
  falsos positivos por imagem negativa nem faz *bootstrap*.
- **Alternativas**: pycocotools (dependência extra só para o AP; o caso aqui é pequeno).

## R8. Recorte do D-Fire (FR-016, FR-025, FR-026)

- **Fonte**: repositório canônico `gaia-solutions-on-demand/DFireDataset` (CC0 1.0). Link oficial
  "only images and labels" num OneDrive; versão alternativa no Kaggle. As imagens `PublicDataset*`
  (HPWREN, FESB, FireNet) mantêm as licenças originais e ficam fora (risco de coincidir com o FIgLib
  do teste).
- **Composição publicada**: 1.164 só fogo, 5.867 só fumaça, 4.658 fogo e fumaça, 9.838 sem nada.
- **Decisão de aquisição**: baixar o zip oficial para `data/external/dfire/`, registrar SHA-256 e
  tamanho, listar o índice e **extrair só as 1.000 imagens sorteadas** (com os rótulos); depois o zip
  pode ser apagado, porque a lista e os hashes das 1.000 ficam versionados. Antes de baixar, o comando
  confere o espaço livre e para se não houver o tamanho do zip mais 10 %. Com a lista já gravada,
  `recortar` só reextrai os itens listados e confere os hashes (clone limpo).
- **Risco de disco**: o zip tem alguns GB, e o disco ficou com **1,8 GB livres** depois de instalar o
  PyTorch (2026-12-06). Mitigações:
  1. baixar o zip à mão num disco externo e registrá-lo com `plumas dfire baixar --zip <arquivo>`;
  2. `--destino` num disco externo;
  3. liberar espaço (o cache do `pip` em `~/.cache/pip` ocupa 1,3 GB; a decisão é do usuário).
  A leitura parcial por requisições HTTP com intervalo foi descartada na implementação: o link oficial
  é um compartilhamento do OneDrive, que não garante um endereço direto com suporte a intervalos.
- **Sorteio** (semente 42, configurável): 600 com `smoke` (proporcional entre "só fumaça" e "fogo e
  fumaça") e 400 negativas (proporcional entre "nada" e "só fogo"), sem `PublicDataset*`.
- **Mapeamento de classes**: o README não documenta qual id é `smoke` e qual é `fire`. A configuração
  assume `smoke: 0, fire: 1`, e `recortar` confere contando as caixas de cada id no zip inteiro contra
  a tabela do README (11.865 de fumaça, 14.692 de fogo, tolerância de 2 %); se não conferir, para.
- **Conversão**: classe `smoke` → 0 (`pluma`); caixas `fire` descartadas; imagens que ficam sem caixa
  são negativos revisados por construção (rótulo vazio). Contagens de cada caso no registro (FR-025).
- **Agrupamento**: o D-Fire não tem identificador de sequência. Os grupos vêm do pHash (limiar 6,
  como na spec 001) entre as 1.000 imagens e contra todo o teste; qualquer par com o teste remove a
  imagem do recorte, com registro, e uma substituta é sorteada.
- **Alternativas**: Kaggle (exige conta e chave; o espelho pode divergir do oficial); FIgLib no treino
  (exigiria anotar caixas, porque o FIgLib não as tem).

## R9. Divisão v2 (FR-023)

- **Decisão**: estender `plumas dividir` com uma regra de **herança**: os grupos já presentes na
  divisão final anterior mantêm o subconjunto; só os grupos novos (D-Fire) são sorteados, 80/20 em
  treino e validação por grupos, com semente fixa. O teste fica idêntico ao da v1, conferido
  automaticamente. A v2 exige `--justificativa` (FR-015 da spec 001).
- **Justificativa**: o sorteio da v1 com novos grupos poderia mover `navio` ou `prototipo-*` de
  subconjunto e quebrar a comparação (FR-023).
- **Alternativas**: sortear tudo de novo (viola o FR-023); divisão separada só para o D-Fire (duas
  fontes de verdade).

## R10. Montagem do conjunto YOLO

- **Decisão**: `plumas detector montar` gera `data/derived/yolo/<id-conjunto>/` com `images/` (cópias
  dos quadros), `labels/` (dos lotes de anotação validados), `train.txt`, `val.txt` e `dados.yaml` do
  Ultralytics. O identificador do conjunto é o hash da lista de (quadro, hash do quadro, hash do
  rótulo). Quadros sem `revisado` são excluídos com motivo (US1, cenário 2). Quadros do teste nunca
  entram; a montagem confere isso e também o pHash contra o teste (SC-003).
- **Justificativa**: o Ultralytics espera pastas `images/` e `labels/` paralelas. Copiar ~1.100 imagens
  pequenas custa ~150 MB, regeneráveis e fora do git.
- **Alternativas**: links simbólicos (o Ultralytics resolve o caminho dos rótulos pelo caminho real em
  algumas versões, o que quebraria a correspondência).

## R11. Versões de pesos e armazenamento

- **Decisão**: identificador `<configuração>-s<semente>-<hash8>`, em que o hash cobre a configuração
  efetiva, a divisão, o conjunto montado e os pesos de partida (ex.: `projeto-s42-3f9a1c2e`,
  `dfire-fase1-s42-…`, `dfire-ajuste-s43-…`). Para cada versão ficam em
  `experiments/modelos/<versao>/`: `pesos.pt` (última época, sem o estado do otimizador, ~5 MB,
  **versionado no git**), `registro.json`, `config.yaml` e `metricas_validacao.csv`. Os demais
  arquivos do Ultralytics (gráficos, checkpoints intermediários) ficam em `data/derived/treinos/`,
  fora do git.
- **Justificativa**: 7 versões × ~5 MB ≈ 35 MB, aceitável no git e exigido pelo Princípio VI (pesos
  com identificador de versão). Os pesos não são reproduzíveis byte a byte com garantia, então não
  podem ser tratados como derivados.
- **Alternativas**: Git LFS (cota e configuração, sem ganho nesse volume); só o hash no git (perde os
  pesos se a estação falhar).

## R12. Avaliações, figuras e previsões

- **Decisão**:
  - `experiments/avaliacoes/<versao>/consulta-<n>/` (versionado): `metricas.json`, `caixas.csv` (cada
    caixa com a classe VP/FP/FN), `quadros.json` (todos os quadros avaliados), as folhas
    `folha_fp_negativos.png` e `folha_fn.png` e `observacoes.md`. O número da consulta é o próximo
    livre (FR-012).
  - As figuras por quadro ficam em `data/derived/inspecao/<versao>/consulta-<n>/` (fora do git):
    64 figuras de até 720×1280 por consulta, vezes 7 versões, pesariam dezenas de MB no git, e são
    regeneráveis a partir de `caixas.csv` (decisão da implementação, 2026-12-06).
  - Figuras com Pillow: referência em verde, previsão em laranja com o escore, rótulo VP/FP/FN; folhas
    de contatos como na spec 001.
  - Previsões: `data/predictions/<versao>/<id-original>.json`, com todas as caixas de escore ≥ 0,001,
    o limiar operacional, o subconjunto e `dentro_da_amostra`. Versionadas (são pequenas).
  - Relatório P1: `experiments/relatorios/p1_<data>.md` gerado a partir das avaliações registradas,
    com a tabela das duas configurações × 3 sementes, a atribuição do HPWREN/FIgLib e do D-Fire e as
    limitações (FR-011).
- **Alternativas**: matplotlib (dependência a mais só para desenhar caixas); MLflow (rejeitado na
  spec 001, R11).

## R13. Interface

- **Decisão**: novos subcomandos da CLI `plumas`, seguindo o contrato da spec 001 (códigos de saída e
  registro de execução): `dfire` (`baixar`, `recortar`), `detector` (`montar`, `treinar`, `avaliar`,
  `inspecionar`, `prever`) e `relatorio p1`. Contrato em [contracts/cli.md](contracts/cli.md).
- **Alternativas**: chamar o `yolo` da linha de comando do Ultralytics direto (não registra divisão,
  lotes nem hashes, e não recusa vazamento).
