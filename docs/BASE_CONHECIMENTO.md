# Base de conhecimento

Contexto reunido para orientar as decisões do projeto. Duas partes:

1. **Lições do protótipo anterior** (atividade de SAM em pluma de fumaça, feita antes deste projeto).
2. **Referências externas** organizadas pelas etapas do [guia](GUIA_PROJETO.md).

Atualizado em 2026-11-16. Quando uma afirmação vier de busca e não de leitura do texto completo, isso
está indicado em **Status**.

---

## 1. Protótipo anterior: segmentação de pluma com SAM

- **Local**: `../modelagem_comp/sam-pluma-fumaca/` (repositório `dbbitz/sam-pluma-fumaca`, notebook
  `sam_pluma_fumaca.ipynb`, executável no Colab).
- **Modelo**: SAM original (`segment_anything`), checkpoint `vit_b`; `vit_h` não foi testado.
- **Imagens**: `pluma-1.jpeg` (fumaça escura sobre céu com nuvens, foto de rodovia pelo para-brisa,
  1200 × 1600) e `pluma-2.jpg` (fumaça branca sobre o mar, nuvens brancas afastadas). Não têm
  metadados de data, hora ou local; servem para ilustração e testes rápidos, não como dados do projeto
  (Princípio I da constituição).
- **Saídas**: `resultados/*_mascara.png`, `*_sobreposicao.png`, `*_recorte.png`.

### 1.1 O que funcionou

| Configuração | IoU* | Componentes | Observação |
|---|---|---|---|
| C0: 1 ponto, maior score | 0,28 | 10 | maior score = céu inteiro (42 % da imagem) |
| C1: só caixa | 0,74 | 5 | caixa resolve a ambiguidade de escala, mas corta a 2ª coluna |
| C2: caixa + 5 positivos | 0,78 | 16 | maior IoU, porém fragmentada (ilhas de nuvem) |
| C3: C2 + 6 negativos | 0,75 | 2 | negativos em nuvens, céu e prédio limpam a borda |
| **C4: C3 + 1 refinamento (`mask_input`) + pós-proc.** | 0,75 | **1** | máscara final escolhida |

\* IoU contra uma referência aproximada por limiar de luminância (`V < 0,62`), conservadora nas bordas
translúcidas: serve para comparar configurações, não como verdade de referência.

### 1.2 Lições que valem para este projeto

1. **Caixa do YOLO como prompt é o ponto de partida certo** (§7 do guia): sozinha já leva o IoU de 0,28
   para 0,74. Em produção não haverá pontos colocados à mão, então o pipeline precisa funcionar com
   caixa (+ talvez pontos automáticos, ex.: centro da caixa como positivo, cantos como negativos).
2. **Não escolher a máscara pelo maior score do SAM.** O score mede confiança, não "ser pluma".
   Selecionar entre as 3 hipóteses (`multimask_output=True`) por um critério explícito e registrado.
3. **O gerador automático (`SamAutomaticMaskGenerator`) não serve para fumaça**: 58 máscaras, nenhuma
   da pluma (IoU máximo 0,02). Fumaça sem borda nítida é descartada pelos filtros de qualidade.
4. **Refinamento iterativo**: 1 iteração estabiliza; 2 iterações encolhem a máscara e apagam a franja
   translúcida.
5. **Pós-processamento** útil e barato: fechamento morfológico com borda replicada, remoção de ilhas
   (< 1 % da maior componente) e preenchimento de buracos (reflexos do para-brisa).
6. **CLAHE não ajudou** (IoU 0,75 → 0,73–0,74; mais fragmentos). O problema na franja é a ausência
   de fronteira física, não falta de contraste numérico. Mesmo assim, qualquer pré-processamento
   testado no projeto deve ser comparado com e sem (§5).
7. **O que dificulta não é a cor parecida com nuvem, é a sobreposição espacial com nuvens e a
   translucidez.** Pluma branca isolada sobre o céu azul foi segmentada até com 1 ponto (Michelson
   0,05 em brilho, mas saturação 0,10 × 0,61 do céu).
8. **Métricas sem referência** (número de componentes, área, fração fora da caixa) ajudam a revisar
   máscaras quando não há gabarito. Mas métricas baseadas em cor (ex.: `claros_%`) dependem da cena.
9. **Base da pluma × prédios** com a mesma luminância (Michelson 0,01): o limite inferior da caixa e
   negativos na base são essenciais. Bom candidato a **exemplo negativo** no conjunto de dados (§3.1).
10. **Limite objetivo inexistente na franja rarefeita**: qualquer contorno ali é uma escolha. Registrar
    o critério de revisão de máscaras (Princípio V) e reportar a incerteza da área aparente.

### 1.3 Código reaproveitável

Funções do notebook que podem virar módulo em `src/`: `segmentar` (com critério de seleção da
hipótese), `pos_processar`, `avaliar` (IoU, precisão, revocação, componentes), `sobrepor` e
`mostrar_resultado` (painel original + prompts / máscara binária / sobreposição com contorno), além do
mapa de erros colorido (acerto / vazamento / perdido).

---

## 2. Referências por etapa do guia

### 2.1 Divisão dos dados e vazamento entre quadros (§2, §4)

- **Glazner et al. (2025). *Find the Leak, Fix the Split: Cluster-Based Method to Prevent Leakage in
  Video-Derived Datasets*.** [arXiv:2511.13944](https://arxiv.org/abs/2511.13944).
  Agrupa quadros visualmente semelhantes antes da divisão, e cada grupo vai inteiro para um único
  subconjunto. Útil se houver poucas sequências e for preciso dividir dentro de um vídeo longo.
  *Status: resumo pela busca.*
- **Ultralytics Academy, "Splits that tell the truth"**
  ([link](https://academy.ultralytics.com/courses/computer-vision-foundations/splits-that-tell-the-truth)).
  Material prático: dividir por chave de grupo (clipe, câmera, dia) e checar quase-duplicatas entre
  conjuntos com *perceptual hash* ou embeddings.
- **Aplicação**: chave de grupo = sequência/vídeo; verificar duplicatas com pHash antes do treino;
  registrar a divisão em arquivo versionado (Princípio II).

### 2.2 Dados públicos de fumaça (complemento ao vídeo próprio, §3)

- **D-Fire** — Venâncio et al. (2023), *Neural Computing and Applications*. ~21.500 imagens com caixas
  de fogo e fumaça já no formato YOLO, incluindo ~9.800 imagens sem fogo nem fumaça (negativos).
  [gaiasd.github.io/DFireDataset](https://gaiasd.github.io/DFireDataset) ·
  [GitHub](https://github.com/gaiasd/DFireDataset). Bom para pré-treino ou para aumentar a variedade;
  o teste final continua sendo o vídeo próprio (§3.1).
  *Licença conferida em 2026-12-05*: CC0 1.0 (repositório canônico
  [gaia-solutions-on-demand/DFireDataset](https://github.com/gaia-solutions-on-demand/DFireDataset)). As
  imagens com prefixo `PublicDataset` vêm de terceiros (inclusive HPWREN) e mantêm as licenças originais;
  ficam fora de qualquer uso junto com o FIgLib (research R9 da spec 001).
  **Uso na spec 002**: recorte de 1.000 imagens (600 com fumaça, 400 negativas; semente 42) para a
  primeira fase do treino; `smoke` → `pluma`, caixas de `fire` descartadas, imagens só com fogo viram
  negativas. Mapeamento `smoke: 0, fire: 1` conferido pelas contagens do README (11.865 caixas de
  fumaça, 14.692 de fogo). *Atribuição*: Venâncio, P. V. A. B. et al. (2022), "An automatic fire
  detection system based on deep convolutional neural networks for low-power, resource-constrained
  devices", *Neural Computing and Applications*. Link oficial do zip (OneDrive) em
  `configs/dados.yaml`; tamanho, data de acesso e SHA-256 ficam em `data/external/dfire/zip.json` e
  são copiados para cá quando o download for feito (pendente: falta espaço em disco, tarefa T034).
- **FIgLib & SmokeyNet** — Dewangan et al. (2022), *Remote Sensing* 14(4):1007,
  [doi:10.3390/rs14041007](https://doi.org/10.3390/rs14041007) ·
  [arXiv:2112.08598](https://arxiv.org/abs/2112.08598). ~25.000 imagens de 315 sequências de câmeras
  fixas (HPWREN, Califórnia), organizadas **por sequência**, o que facilita a divisão sem vazamento.
  SmokeyNet usa informação espaço-temporal. Dados: http://hpwren.ucsd.edu/HPWREN-FIgLib/.
  *Licença conferida em 2026-12-05*: CC BY-NC 4.0 ([HPWREN Data Use](https://www.hpwren.ucsd.edu/cc.html)),
  com uso em pesquisa e ensino permitido, **atribuição obrigatória** ("Data courtesy of HPWREN, University
  of California San Diego" + https://www.hpwren.ucsd.edu/ + Dewangan et al., 2022) e proibição de
  redistribuir o recorte como conjunto de dados. Em 2026-12: 528 sequências; nomes
  `<epoch>_<deslocamento em s até a pluma visível>.jpg`. **Usado na spec 001** como fonte dos 50
  negativos do teste (`data/metadata/negativos_publicos.yaml`).
- **SMOKE5K** — Yan, Zhang & Barnes (2022), *Transmission-Guided Bayesian Generative Model for Smoke
  Segmentation*, AAAI. [arXiv:2303.00900](https://arxiv.org/abs/2303.00900) ·
  [GitHub](https://github.com/redlessme/Transmission-BVM). 1.400 imagens reais + 4.000 sintéticas com
  máscara por pixel; subconjunto "Difficult" com fumaça transparente. Útil para **avaliar** as
  máscaras do SAM contra anotações humanas. Discute explicitamente a semitransparência da fumaça.
  *Status: licença e formato das anotações não verificados.*

### 2.3 Detector YOLO (§6)

- **Ultralytics YOLO** (documentação: https://docs.ultralytics.com). Registrar versão do pacote e do
  modelo (ex.: `yolo11n.pt`), `imgsz`, `epochs`, `seed`, `deterministic` e os parâmetros de aumento
  de dados (`hsv_*`, `degrees`, `fliplr`, `mosaic`...). Cuidado: `fliplr` é plausível, mas inverte a
  direção aparente do deslocamento; não afeta o detector, mas não deve ser usado em análises de
  direção.
- **Escolha da spec 002 (2026-12-06)**: Ultralytics **8.4.228** com **YOLO26n** (`yolo26n.pt`, pesos
  COCO, 2,57 M parâmetros, SHA-256 `9b09cc8b…8ad4fef`), PyTorch 2.15.0 só CPU. **Licença AGPL-3.0**: o
  código do projeto que usa o pacote e os pesos derivados herdam a AGPL se forem publicados; com o
  repositório privado não há obrigação, mas abri-lo exige licença compatível (ou licença comercial da
  Ultralytics). Cuidados do pacote, tratados em `plumas.detector`: telemetria e downloads desligados
  (`YOLO_OFFLINE=1`), sem `pip install` automático (`YOLO_AUTOINSTALL=False`), troca global do
  `PIL.Image.open` desfeita; no primeiro treino o pacote baixa a fonte `Arial.ttf` (sem enviar dados).
  O `model.val()` do YOLO26 avalia previsões diferentes das do `predict` (sem supressão de caixas
  sobrepostas nem recorte à imagem); por isso o projeto usa avaliador próprio (research R7 da 002).
- **"YOLO-Based Models for Smoke and Wildfire Detection in Ground and Aerial Images"**, *Fire* 7(4):140
  (2024), [MDPI](https://mdpi.com/2571-6255/7/4/140). Comparação de versões do YOLO em fumaça.

### 2.4 Segmentação com SAM (§7)

- **Kirillov et al. (2023). *Segment Anything*.** ICCV. [arXiv:2304.02643](https://arxiv.org/abs/2304.02643).
  Modelo usado no protótipo.
  - **Checkpoint da etapa 003** (baixado em 2026-12-06): `sam_vit_b_01ec64.pth`, ViT-B, 375 MB,
    licença Apache-2.0. Fonte: `https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth`.
    SHA-256 `ec2df62732614e57411cdcf32a23ffdf28910380d03139ee0f4fcbe91eb8c912`, gravado em
    `configs/segmentacao.yaml`. O arquivo fica fora do git, em `data/external/modelos/`, e roda pelo
    Ultralytics (`build_sam_vit_b`): as chaves batem com as do checkpoint da Meta.
  - O escore de cada hipótese é a IoU *prevista* pelo modelo, sem limite superior: no teste com o
    checkpoint real, saíram valores um pouco acima de 1. Não interpretar como probabilidade.
- **Ravi et al. (2024). *SAM 2: Segment Anything in Images and Videos*.**
  [arXiv:2408.00714](https://arxiv.org/abs/2408.00714) (ICLR 2025). Memória em fluxo: um prompt
  (caixa, pontos ou máscara) em um quadro é propagado pelo vídeo, gerando máscaras consistentes no
  tempo. Candidato natural para §8, mas fumaça translúcida e sem borda pode quebrar a premissa de
  "objeto". Comparar com SAM por quadro + caixas do YOLO.
  - **Checkpoint da etapa 004** (baixado em 2026-12-06): `sam2.1_hiera_tiny.pt`, SAM 2.1 *tiny*,
    156 MB, licença Apache-2.0. Fonte:
    `https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt`; SHA-256
    `7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69`.
  - **Adaptador** (`src/plumas/segmentacao/propagacao.py`): o `SAM2VideoPredictor` do Ultralytics
    8.4.228 roda sobre os PNG extraídos com um *dataset* mínimo (`mode="video"`, `frames`, `frame`) e
    `batch = ([caminho], [bgr], [""])`. O modelo é montado com `build_sam2_t`, e o nome do arquivo
    precisa conter `sam2.1`. CPU: ~2,7 s por quadro e pico de 1,3 GB. O escore devolvido é binário.
  - **Resultado no `caio-fixo`** (etapa 004): a máscara acompanha a coluna escura nos 64 quadros, sem
    perder o objeto. Concorda com o SAM ViT-B por quadro (IoU 0,92 e 0,95 em f0 e f15).
- **"Promptable Fire Segmentation: Unleashing SAM2's..." (2025).**
  [arXiv:2510.21782](https://arxiv.org/abs/2510.21782). Caixas como prompt para SAM 2 em vídeo de
  fogo (chamas, não fumaça). Modelo de pipeline YOLO → SAM 2. *Status: resumo pela busca.*

### 2.5 Super-resolução (§5)

- **Wang et al. (2021). *Real-ESRGAN: Training Real-World Blind Super-Resolution with Pure Synthetic
  Data*.** ICCVW. [arXiv:2107.10833](https://arxiv.org/abs/2107.10833). Modela ruído, borrão,
  compressão JPEG e artefatos de *ringing*; candidato padrão.
- **Evidência empírica (mista)**: tese da TU Wien
  ([repositum](https://repositum.tuwien.at/handle/20.500.12708/229982)) — SR não melhorou
  substancialmente a detecção com YOLO no geral, ajudou em objetos pequenos e de alto contraste e
  **criou artefatos que pioraram a precisão em objetos brancos**, além de aumentar o tempo de
  processamento. Relevante: plumas brancas e de baixo contraste são o caso desfavorável. Ganhos
  relatados em outros domínios (aéreo, infravermelho) são de ~2–3 % de mAP.
  *Status: resumo pela busca.*
- **Aplicação**: a SR é hipótese a testar (pergunta 5 do §2), não um passo padrão. Comparar com e sem
  nas mesmas imagens de teste e inspecionar bordas.

### 2.6 Associação temporal (§8)

- **Bewley et al. (2016). *Simple Online and Realtime Tracking* (SORT).** ICIP.
  [arXiv:1602.00763](https://arxiv.org/abs/1602.00763). Kalman + algoritmo húngaro com custo IoU.
- **Zhang et al. (2022). *ByteTrack: Multi-Object Tracking by Associating Every Detection Box*.**
  ECCV. [arXiv:2110.06864](https://arxiv.org/abs/2110.06864). Segunda passagem com detecções de baixa
  confiança; recupera a pluma em quadros com contraste ruim. Disponível no Ultralytics
  (`model.track(tracker="bytetrack.yaml")`).
- **Observação**: com uma pluma por cena, a associação pode ser simples (maior IoU / menor distância
  de centroides). O filtro de Kalman **interpola** posições; para respeitar o Princípio VII, quadros
  sem detecção devem ser marcados como lacuna, não preenchidos com a previsão do rastreador.

### 2.7 Vídeo de pluma e vento (§8, §9)

- **Snee et al. (2023). *Image analysis of volcanic plumes: A simple calibration tool to correct for the
  effect of wind*.** *Volcanica*. [link](https://jvolcanica.org/ojs/index.php/volcanica/article/view/151).
  Mostra que altura e posição aparentes dependem do ângulo entre a linha de visada da câmera e o
  vento; propõe girar o plano da imagem para a direção do vento. Base para discutir a perspectiva
  (§9) nas limitações.
- **Koushafar, Sohn & Gordon (2023). *Deep Convolutional Neural Network for Plume Rise Measurements in
  Industrial Environments*.** *Remote Sensing* 15(12):3083,
  [MDPI](https://mdpi.com/2072-4292/15/12/3083) · [arXiv:2302.07416](https://arxiv.org/abs/2302.07416).
  DPRNet (Mask R-CNN modificado) segmenta a pluma de chaminé em vídeo, ajusta um modelo à linha
  central e estima a elevação; compara com a parametrização de Briggs (que subestimou). É o trabalho
  mais próximo do nosso pipeline, mas usa calibração da câmera para passar a metros. Sem calibração,
  ficamos nas medidas aparentes (Princípio III).
- **Mingotti & Woods**, *Communications Earth & Environment* (2024),
  [doi:10.1038/s43247-024-01402-x](https://www.nature.com/articles/s43247-024-01402-x). Pluma
  vulcânica inclinada pelo vento, com velocidade horizontal estimada a partir de vórtices no vídeo.
  *Status: resumo pela busca.*

### 2.8 ERA5 (§9)

- **Hersbach et al. (2020). *The ERA5 global reanalysis*.** *Q. J. R. Meteorol. Soc.* 146(730):
  1999–2049. [doi:10.1002/qj.3803](https://doi.org/10.1002/qj.3803). Referência obrigatória ao usar
  ERA5. Grade de ~31 km (0,25° na distribuição), horária.
- **Conjunto CDS**: *ERA5 hourly data on single levels from 1940 to present*,
  [doi:10.24381/cds.adbb2d47](https://doi.org/10.24381/cds.adbb2d47). Variáveis `10m_u_component_of_wind`
  (`u10`), `10m_v_component_of_wind` (`v10`), `2m_temperature` (`t2m`), em m s⁻¹ e K. Níveis de
  pressão: [doi:10.24381/cds.bd0915c6](https://doi.org/10.24381/cds.bd0915c6) (para plumas altas).
- **Convenção de sinal (conferida)**: `u` positivo = vento soprando **para leste**; `v` positivo =
  soprando **para norte** (catálogo CDS / Earth Engine). Ou seja, `(u, v)` aponta para **onde o vento
  vai**. A direção meteorológica ("de onde vem", 0° = norte, sentido horário) é
  `dir = atan2(−u, −v)` em graus, módulo 360 (forma usada no notebook oficial do
  [ERA-Explorer](https://era-explorer.climate.copernicus.eu/notebooks/content/wind/wind_annual_climatology.html)).
  Para comparar com o deslocamento da pluma, usar o vetor "para onde vai" `(u, v)`, não `dir`.
- **Acesso pelo CDS** (conferido em 2026-12-06 em [How to API](https://cds.climate.copernicus.eu/how-to-api)):
  - `~/.cdsapirc` com duas linhas, `url: https://cds.climate.copernicus.eu/api` e
    `key: <PERSONAL-ACCESS-TOKEN>`; a chave é só o *token*, sem `UID:`;
  - cliente `cdsapi` ≥ 0.7.7;
  - a licença do conjunto (CC-BY 4.0) precisa ser aceita à mão no fim do formulário de download.

  O passo a passo do projeto está em `docs/ERA5_CDS.md`. A etapa 005 usa os níveis únicos `u10`,
  `v10`, `u100`, `v100`, `t2m` e o geopotencial da superfície (relevo do modelo = `z / 9,80665`).
- **Aviso do próprio catálogo**: o vento de 10 m do modelo difere de observações locais porque
  relevo e edificações são representados só em média → escala de grade (Princípio VII).

### 2.9 Modelo físico de pluma (contexto da figura do guia)

- **Turner, D. B. (1970). *Workbook of Atmospheric Dispersion Estimates*.** U.S. PHS Pub. 999-AP-26.
  [archive.org](https://archive.org/download/in.ernet.dli.2015.165670/2015.165670.Workbook-Of-Atmospheric-Dispersion-Estimeates_text.pdf).
  Modelo gaussiano de pluma (fonte em altura efetiva `H = h + Δh`, vento `U` em `x`) e classes de
  estabilidade de Pasquill–Gifford (A–F) que definem `σ_y`, `σ_z`. É o item (iii) do §8: só entra
  como trajetória de modelo físico, com hipóteses declaradas (Princípio IV).

### 2.10 Pré-processamento fotométrico

- **CLAHE** — Zuiderveld, K. (1994). *Contrast Limited Adaptive Histogram Equalization*. In *Graphics
  Gems IV*, Academic Press. Testado no protótipo sem ganho (§1.2, item 6).

---

## 3. Armadilhas de notação a evitar

- **Colisão de nomes `u`, `v`**: o guia escreve o centroide como `c_t = (u_t, v_t)` em coordenadas de
  imagem, e o ERA5 usa `u`, `v` para o vento. No código e no relatório, usar `(x, y)` (ou
  `(col, lin)`) para a imagem e reservar `u`, `v` para o vento.
- **Eixo vertical da imagem aponta para baixo**: `Δy > 0` na imagem significa "descendo", enquanto
  `v > 0` no ERA5 significa "para norte". A correspondência entre direções da imagem e pontos
  cardeais depende do azimute da câmera, que precisa ser registrado nos metadados (§3.2).
- **Componente horizontal na imagem ≠ vento horizontal**: a câmera vê uma projeção. O vento ao longo
  da linha de visada quase não aparece no deslocamento lateral (ver Snee et al., 2023).

## 4. Perguntas em aberto alimentadas por estas referências

- Usar SAM (por quadro, caixas do YOLO) ou SAM 2 (propagação em vídeo)? Testar ambos em uma
  sequência curta com máscaras revisadas.
- Pré-treinar o YOLO em D-Fire/FIgLib e ajustar com o vídeo próprio, ou treinar só com dados
  próprios? Em ambos os casos o teste é o vídeo próprio.
- ERA5 em níveis únicos (10 m) ou de pressão (ex.: 925/850 hPa) depende da altura aparente da pluma
  e do relevo do local.
