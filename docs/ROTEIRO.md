# Roteiro do projeto

Sequência de etapas para transformar o [guia](GUIA_PROJETO.md) em specs do Spec Kit. Cada etapa abaixo
vira **uma** spec (`/speckit-specify`), na ordem indicada. Os princípios citados (I–VII) são os da
[constituição](../.specify/memory/constitution.md); as referências estão na
[base de conhecimento](BASE_CONHECIMENTO.md).

Criado em 2026-11-16.

## Visão geral

```
Etapa 0 (decisões + vídeo)
   │
   ▼
001 Dados ──► 002 Detector YOLO ──► 003 SAM + atributos ──► 004 Análise temporal ──► 005 ERA5
                     │                     │
                     └──────► 006 Super-resolução (opcional) ◄┘
```

| Etapa | Spec | Saída principal | Depende de | Guia |
|-------|------|-----------------|------------|------|
| 0 | — (decisões, sem código) | definição de pluma, perguntas, vídeo gravado | — | §1, §2, §3.1 |
| 1 | `001-dados` | `data/` organizado, metadados, quadros, divisão versionada | 0 | §3, §4, §5 |
| 2 | `002-detector-yolo` | pesos, métricas no teste, figuras de inspeção | 1 + anotações | §6 |
| 3 | `003-segmentacao-sam` | máscaras revisadas, tabela de atributos aparentes | 2 | §7 |
| 4 | `004-analise-temporal` | série temporal de atributos, `Δc`, lacunas | 3 | §8 |
| 5 | `005-era5` | tabela vento × deslocamento, figuras de comparação | 4 + metadados | §9 |
| 6 | `006-super-resolucao` *(opcional)* | comparação com e sem SR | 2, 3 | §5 |

**Dica de risco**: antes de refinar cada etapa, vale passar uma versão mínima de 002 → 004 com poucos
quadros para descobrir cedo se o vídeo serve (pluma visível, câmera estável, duração suficiente).

**Transversal a todas as specs** (Princípio VI): configuração em arquivos versionados
(`configs/*.yaml`), sementes fixas, scripts executáveis do início ao fim e registro de cada
experimento. A ferramenta de registro (planilha, MLflow ou YAML/JSON versionados) deve ser decidida
na spec 001 ou 002.

---

## Etapa 0 — Decisões e coleta (antes do Spec Kit)

Não é uma spec: são decisões de pesquisa que todas as specs usam. Registrar o resultado no `CLAUDE.md`
(tabela "Registro do processo" e "Decisões em aberto").

- [x] **Definição de pluma** (§1) — *decidido em 2026-11-16*: qualquer emissão **visível** de gases
      ou fumaça a partir de uma fonte, sem restringir o tipo, para que o modelo generalize.
  - **Entra**: fumaça de chaminé, queimada, incêndio, veículos e escapes industriais; vapor
    condensado (torres de resfriamento, escapes de vapor); fumaça escura, cinza, branca e
    translúcida, inclusive quando já está se dispersando, desde que ainda seja distinguível do fundo.
  - **Fica de fora**: gases invisíveis em RGB (CO₂, escape quente sem fuligem); poeira levantada pelo
    vento (não é emissão de gás); nuvens, neblina e névoa seca sem fonte identificável.
  - **Rótulo**: classe única `pluma` no detector. O tipo visual (escura / branca / vapor /
    translúcida) e a fonte, quando conhecida, são registrados como **atributos** da anotação ou dos
    metadados, para permitir avaliar o desempenho por tipo (pergunta 1 do §2) sem dividir a classe.
  - **Negativos obrigatórios** (§3.1): nuvens (inclusive próximas ou atrás da pluma), neblina,
    névoa seca, poeira, reflexos e brilho do céu.
  - **Consequência para os dados**: generalizar exige variedade. Só o vídeo próprio não cobre todos
    os tipos, então os dados públicos (D-Fire, FIgLib, SMOKE5K) passam a ser recomendados para treino,
    com o vídeo próprio como teste (Princípio II). Vapor branco tende a ser confundido com nuvem: é o
    caso difícil a monitorar.
- [x] **Perguntas de pesquisa** (§2) — *decidido em 2026-11-16*: adotadas as perguntas 1 a 4 do
      guia, adaptadas à definição geral de pluma; a 5 é condicional. Cada uma tem critério de
      avaliação e é respondida **no conjunto de teste** (vídeo próprio), como exige a constituição.

  | # | Pergunta | Como avaliar | Spec |
  |---|----------|--------------|------|
  | P1 | O detector identifica plumas de **diferentes tipos** (escura, branca, vapor, translúcida) e em diferentes condições de iluminação, distância, contraste e fundo, sem confundi-las com nuvens, neblina ou poeira? | precisão, revocação e mAP@0.5 no teste, **estratificados** por tipo de pluma e por condição de captura; taxa de falsos positivos nas imagens negativas | 002 |
  | P2 | A segmentação com SAM, usando as caixas do detector, representa de forma consistente a forma visível da pluma? | IoU, precisão e revocação contra um subconjunto anotado à mão; proporção de máscaras aceitas / corrigidas / rejeitadas na revisão; número de componentes; estabilidade da área entre quadros consecutivos | 003 |
  | P3 | Como a área aparente, a orientação e o centroide da pluma variam entre imagens consecutivas? | séries temporais em px e proporções; distribuição de `Δc_t` (módulo e direção) e de `Δárea`; fração do tempo coberta por detecções e duração das lacunas | 004 |
  | P4 | A direção do deslocamento aparente é compatível com a direção do vento do ERA5 no local e horário? | diferença angular entre o deslocamento projetado com o azimute da câmera e o vetor `(u, v)`; fração dos intervalos com diferença abaixo de um limiar definido antes da análise; leitura como **associação**, nunca causalidade | 005 |
  | P5 *(condicional)* | A super-resolução melhora a detecção ou a segmentação em plumas pequenas sem introduzir erros relevantes? | comparação pareada com e sem SR nas mesmas imagens de teste (métricas de P1 e P2) e inspeção de artefatos | 006 |

  **Condição para P5**: só entra se, após a spec 001, uma parte relevante das plumas no teste ocupar
  poucos pixels (o limiar de "pequena" é definido na spec 001 a partir da distribuição das áreas das
  caixas). Caso contrário, fica registrada como fora do escopo, com justificativa.

  **Limites já previstos**: P3 e P4 dependem de o vídeo próprio ter duração e estabilidade de câmera
  suficientes; P4 depende do azimute da câmera e só observa a componente do vento perpendicular à
  linha de visada (ver `BASE_CONHECIMENTO.md` §3).
- [x] **Gravar o vídeo próprio** (§3.1) → decisão de 2026-12-05: adotado `media/video-fogos.MP4`,
      com as limitações registradas abaixo. Para um vídeo novo, de preferência mais de uma sequência (dias ou ângulos
      diferentes), com tripé. Anotar na hora:
  - data e hora com fuso; coordenadas GPS da câmera e incerteza;
  - **azimute da câmera** (bússola do celular) e inclinação aproximada;
  - modelo da câmera, resolução, taxa de quadros; condições (sol, nuvens, contraluz);
  - posição aproximada da fonte da pluma, se conhecida.
- [ ] **Gravar negativos**: nuvens, vapor, neblina, estruturas parecidas com pluma.

### Achados sobre o material em `media/` (2026-12-01)

Inspeção visual por amostragem (9 quadros por vídeo) e busca de metadados nos arquivos de vídeo, que
não revelou data de criação nem localização. Autoria de todos os arquivos desconhecida.

| Arquivo | Conteúdo | Limitações | Uso proposto |
|---|---|---|---|
| `video-fabrica-caio.mp4` (360×360, 30 fps, ~32 s) | pluma escura e pluma clara, nuvens; câmera quase fixa | baixa resolução; topo cortado; pequenos deslocamentos | treino/validação; piloto de 002 → 004 |
| `pluma-incendio-fabrica.mp4` (720×1272, 30 fps, ~24 s) | pluma escura e fumaça clara, nuvens; câmera em veículo | câmera móvel; texto sobreposto; retrovisor; topo cortado | treino/validação; não serve para P3/P4 |
| `novo-projeto-2-.avif` (984×620) | pluma escura, rodovia | bordas laterais desfocadas artificiais; topo cortado | treino/validação |
| `Navio-pluma.jpg` (1086×652) | pluma escura de navio | marca-d'água aparente; origem desconhecida | treino/validação, se a origem for confirmada |
| `pluma-1.jpeg`, `pluma-2.jpg` | imagens do protótipo | sem metadados | ilustração e testes rápidos |

- **Mesmo evento provável**: os dois vídeos e o `.avif` aparentam mostrar o incêndio na fábrica da
  Caio. Formam um único grupo na divisão.
- **Não substituem o vídeo próprio**: confirmados como de terceiros (2026-12-05); ficam fora do teste.
- **Duas plumas por cena** contrariam a hipótese de uma pluma por cena da etapa 004.
- `media/readme.md` aponta um vídeo do YouTube ainda não avaliado.
- **Negativos**: nenhum arquivo dedicado.

### Material próprio adicionado em 2026-12-05

Material do grupo. Metadados lidos do arquivo (EXIF / contêiner MP4) e complementados pelo autor.

| Arquivo | Conteúdo | Metadados | Limitações | Uso proposto |
|---|---|---|---|---|
| `video-fogos.MP4` (1280×720, vertical, ~30 fps, 6,7 s, 200 quadros, com áudio) | fumaça de fogos de artifício à noite, iluminada em cores variáveis; público na borda | **gravação**: 2023-02-11 22:07 (−03:00) = **2023-02-12 01:07 UTC** (informada pelo autor); **local**: estacionamento da Neo Química Arena, São Paulo; GPS do arquivo −23,5457, −46,4726, alt. ~792 m (coerente com o local informado; incerteza não registrada); câmera: celular (modelo não registrado no arquivo) | arquivo reexportado (`mp42`, 720p): o `creation_time` do contêiner (2026-12-05 22:57 UTC) é a data da exportação, não da gravação; fumaça ocupa quase todo o quadro, vinda de vários pontos (sem pluma delimitada); cor muda a cada quadro; câmera na mão; curto demais para P3/P4; azimute não registrado | **vídeo próprio do §3.1** (decisão do grupo, 2026-12-05); **teste da P1** (tipo "fumaça de pirotecnia iluminada"); **bloqueado para P3/P4** pelo FR-005 da spec 001 (câmera na mão, sem azimute) |

- O original do vídeo (`.MOV` do celular), se existir, deve substituir o MP4 reexportado como fonte,
  porque preserva a resolução e a data de gravação. O MP4 atual não deve ser apagado.
- **Decisão de 2026-12-05**: o grupo adotou este vídeo como o vídeo próprio do §3.1, ciente das
  limitações. Consequências:
  - o teste fica com um único grupo, de ~13 quadros a 2 quadros/s (menos após o filtro pHash), o que
    limita o alcance estatístico da P1 e sua generalização para outros tipos de pluma;
  - P3 e P4 não podem usar este vídeo (FR-005). A P3 pode seguir com `video-fabrica-caio.mp4` como
    piloto, fora do teste; a P4 fica sem vídeo elegível (falta azimute e câmera estável), o que deve
    constar no relatório como limitação;
  - um vídeo novo com câmera fixa, ≥ 30 s e azimute registrado pode ser adicionado depois sem refazer
    a divisão de treino/validação.

**Pronto quando**: as definições estão escritas e há pelo menos um vídeo com todos os metadados acima.

---

## 001 — Dados, metadados e divisão

**Estado**: spec em rascunho em [`specs/001-dados/spec.md`](../specs/001-dados/spec.md) (2026-12-01), esclarecida em
2026-12-05 (4 perguntas: negativos públicos no teste, plumas fundidas, autoria de `media/`, padrões
confirmados). Implementada em 2026-12-06 (pacote `plumas`); **divisão v1 final** em
`data/splits/divisao_v1.yaml`: treino = `caio-*` + `prototipo-*`, validação = `navio`, teste =
`fogos-arena` + 50 negativos do FIgLib (10 sequências).

**Objetivo**: organizar os dados brutos de forma imutável e rastreável e definir a divisão
treino/validação/teste **antes** de qualquer treino.

**Escopo**
- Estrutura `data/raw/` (originais, nunca alterados) e `data/derived/` (tudo que é gerado).
- Arquivo de metadados por vídeo (ex.: YAML) com os campos da Etapa 0.
- Extração de quadros com taxa configurável; cada quadro ligado ao vídeo de origem e ao instante
  (UTC) calculado.
- Registro de cada transformação (redimensionamento, orientação, formato).
- Detecção de quadros quase idênticos (pHash) para reduzir redundância e checar vazamento.
- Divisão agrupada por sequência/local/data, salva em arquivo versionado.
- Integração de dados públicos opcionais (D-Fire, FIgLib) com origem registrada.
- Definição da ferramenta de anotação (CVAT ou Label Studio) e do formato (YOLO).

**Fora do escopo**: treino de modelos, anotação em si (é trabalho manual, feito após esta spec).

**Princípios**: I, II, VI, VII. **Guia**: §3, §4, §5.

**Critérios de aceite**
- Nenhum arquivo em `data/raw/` é modificado por qualquer script.
- Todo quadro derivado tem origem, instante UTC e transformações registrados.
- Nenhuma sequência aparece em mais de um subconjunto; o teste contém o vídeo próprio.
- Repetir a extração e a divisão com a mesma configuração gera o mesmo resultado.

**Decisões a tomar nesta spec**: taxa de extração; limiar de pHash; proporções da divisão;
ferramenta de anotação e esquema de atributos (tipo visual, fonte); ferramenta de registro de
experimentos; critério de "pluma pequena" que decide se P5 entra.

**Prompt sugerido**
```
/speckit-specify Organizar os dados do projeto de detecção de plumas: estrutura data/raw (originais imutáveis) e data/derived; arquivo de metadados por vídeo (fonte, data/hora UTC e fuso original, coordenadas e incerteza, azimute da câmera, modelo, resolução, taxa de quadros, condições); extração de quadros com taxa configurável, ligando cada quadro ao vídeo e ao instante UTC e registrando cada transformação; detecção de quadros quase idênticos por pHash; divisão treino/validação/teste agrupada por sequência, local e data, salva em arquivo versionado e definida antes de qualquer treino, com o vídeo próprio no teste; inclusão opcional de dados públicos (D-Fire, FIgLib) com origem registrada; definição da ferramenta e do formato de anotação (YOLO, classe única pluma, com atributos de tipo visual e fonte); análise da distribuição de áreas das caixas para definir o critério de pluma pequena que decide se a pergunta P5 entra. Seguir docs/ROTEIRO.md (etapa 001) e a constituição.
```

---

## 002 — Detector YOLO

**Objetivo**: treinar e avaliar um detector da classe "pluma" e entender onde ele erra.

**Estado (2026-12-06)**: spec, plano e tarefas em `specs/002-detector-yolo/`; código implementado
(`plumas detector montar|treinar|avaliar|inspecionar|prever`, `plumas dfire`, `plumas relatorio p1`)
e testado com dados sintéticos. Os treinos reais esperam a anotação no CVAT (T017) e, para a
comparação com o D-Fire, espaço em disco para o zip (T034).

**Escopo**
- Escolha e registro da versão (pacote Ultralytics e modelo base).
- Treino com configuração versionada: `imgsz`, épocas, semente, aumento de dados plausível.
- Comparação opcional: só dados próprios × pré-treino em D-Fire/FIgLib + ajuste nos próprios.
- Avaliação no conjunto de teste (precisão, revocação, mAP) separada por condição (iluminação,
  distância, fundo) quando houver metadados para isso — pergunta 1 do §2.
- Figuras com anotações × predições sobrepostas; análise de falsos positivos nos negativos.
- Pesos e previsões salvos com identificador de versão.

**Fora do escopo**: segmentação, rastreamento.

**Princípios**: II, V, VI. **Guia**: §6.

**Critérios de aceite**
- Métricas finais vêm só do teste, que não influenciou hiperparâmetros nem limiares.
- Treino reproduzível a partir do arquivo de configuração e da semente.
- Há figuras de inspeção com acertos, falsos positivos e falsos negativos.

**Cuidados**: `fliplr` é plausível para o detector, mas inverte a direção aparente; não reutilizar
imagens aumentadas em análises de direção.

**Prompt sugerido**
```
/speckit-specify Treinar e avaliar um detector YOLO (Ultralytics) para a classe pluma usando a divisão versionada da spec 001: registrar versão do pacote e do modelo, resolução de entrada, épocas, sementes e parâmetros de aumento de dados plausíveis em arquivo de configuração; comparar treino só com dados próprios versus pré-treino em dados públicos; avaliar precisão, revocação e mAP apenas no conjunto de teste, separando por condição de captura quando houver metadados; gerar figuras de anotações versus predições e analisar falsos positivos nos negativos; salvar pesos e previsões com identificador de versão. Seguir docs/ROTEIRO.md (etapa 002) e a constituição.
```

---

## 003 — Segmentação com SAM e atributos aparentes

**Objetivo**: transformar cada caixa do YOLO numa máscara revisada e extrair atributos aparentes.

**Estado (2026-12-06)**: spec, plano e tarefas em `specs/003-segmentacao-sam/`. Código implementado
(`plumas sam baixar|segmentar|figuras|revisar|exportar-cvat|importar-correcoes|importar-referencias|atributos|avaliar`
e `plumas relatorio p2`) e testado com um segmentador falso. A comparação com SAM 2 ficou para a 004.
**Pendentes**:
- ~~baixar o checkpoint ViT-B~~ (feito: hash gravado em `configs/segmentacao.yaml`);
- segmentar com os lotes de referência (depende da anotação de caixas, T017 da 002);
- revisar as propostas;
- anotar as máscaras de referência (10 de ajuste + 14 de avaliação + 5 em dobro);
- fixar o critério antes de consultar a avaliação.

**Escopo**
- SAM com a caixa do YOLO como prompt (lições do protótipo em `BASE_CONHECIMENTO.md` §1.2):
  `multimask_output=True` com critério explícito de seleção (não o maior score), 1 iteração de
  refinamento, pós-processamento (fechamento, ilhas, buracos).
- Opcional: comparar SAM por quadro × SAM 2 com propagação no vídeo.
- Fluxo de **revisão** das máscaras com status registrado (aceita / corrigida / rejeitada).
- Avaliação: IoU contra um subconjunto anotado à mão; métricas sem referência (componentes, fração
  fora da caixa) — pergunta 2 do §2.
- Atributos por máscara aceita: área (px), largura e altura (px), razão, centroide `(x, y)`,
  orientação principal, fração da imagem.

**Fora do escopo**: associação entre quadros; qualquer conversão para metros.

**Princípios**: III, V, VI, VII. **Guia**: §7.

**Critérios de aceite**
- Atributos só vêm de máscaras com status "aceita" ou "corrigida".
- Todas as colunas têm unidade (px ou fração) e o termo "aparente".
- Usar `(x, y)` para a imagem, nunca `(u, v)` (ver `BASE_CONHECIMENTO.md` §3).

**Prompt sugerido**
```
/speckit-specify Segmentar a pluma com SAM usando as caixas do detector YOLO (spec 002) como prompt: gerar as 3 hipóteses e escolher por critério explícito (não pelo maior score), aplicar 1 iteração de refinamento com mask_input e pós-processamento morfológico, conforme as lições do protótipo em docs/BASE_CONHECIMENTO.md; comparar opcionalmente com SAM 2 propagando no vídeo; criar fluxo de revisão com status por máscara; avaliar com IoU num subconjunto anotado à mão e com métricas sem referência; extrair atributos aparentes (área, largura, altura, razão, centroide (x, y), orientação, fração da imagem) apenas de máscaras revisadas, em pixels ou proporções. Seguir docs/ROTEIRO.md (etapa 003) e a constituição.
```

---

## 004 — Análise temporal e deslocamento aparente

**Objetivo**: acompanhar a pluma ao longo da sequência e medir o deslocamento aparente.

**Escopo**
- Associação entre quadros (distância de centroides, IoU de caixas ou máscaras, consistência
  temporal); com uma pluma por cena, começar pelo critério simples; ByteTrack como alternativa.
- Série temporal dos atributos por pluma e instante UTC.
- Deslocamento aparente `Δc_t = c_{t+1} − c_t` em pixels; taxa em px/s só usando o intervalo real
  entre quadros.
- Registro explícito de **lacunas** (quadros sem detecção ou com máscara rejeitada), sem interpolar.
- Figuras: trajetória do centroide sobre a imagem, séries de área/orientação — pergunta 3 do §2.

**Fora do escopo**: vento, velocidade física em m/s.

**Princípios**: III, IV, VII. **Guia**: §8.

**Critérios de aceite**
- Nenhum valor é preenchido em lacunas; lacunas aparecem nas tabelas e figuras.
- Deslocamentos em px (ou px/s), nunca em m ou m/s.
- Se um rastreador com Kalman for usado, as posições previstas não entram como observação.

**Prompt sugerido**
```
/speckit-specify Associar as detecções e máscaras da pluma entre quadros consecutivos (distância de centroides, sobreposição de caixas ou máscaras, consistência temporal; ByteTrack como alternativa), montar a série temporal dos atributos aparentes por instante UTC, calcular o deslocamento aparente Δc_t = c_{t+1} − c_t em pixels (e px/s usando o intervalo real entre quadros), registrar lacunas sem detecção sem interpolar nem usar posições previstas pelo rastreador, e gerar figuras de trajetória do centroide e de variação de área e orientação. Seguir docs/ROTEIRO.md (etapa 004) e a constituição.
```

---

## 005 — Integração com o ERA5

**Objetivo**: associar cada observação ao vento do ERA5 e comparar direções, sem afirmar causalidade.

**Escopo**
- Escolha e registro do produto (níveis únicos `u10`/`v10`/`t2m` ou níveis de pressão), variáveis,
  unidades, resolução, período e método de extração (célula mais próxima ou interpolação descrita).
- Download reproduzível via API do CDS (credenciais fora do repositório); arquivos brutos em
  `data/raw/era5/`.
- Conversão de horários para UTC e associação espaço-temporal com cada quadro/intervalo.
- Conversão do deslocamento da imagem para direção no plano usando o **azimute da câmera**, com as
  hipóteses declaradas (só a componente perpendicular à linha de visada é observável).
- Comparação de direções (ângulo entre o deslocamento aparente e o vetor `(u, v)`, que aponta para
  onde o vento vai) — pergunta 4 do §2.

**Fora do escopo**: modelo de dispersão (gaussiano); entra só como discussão, se entrar.

**Princípios**: IV, VI, VII. **Guia**: §9.

**Critérios de aceite**
- A convenção de `u`/`v` e a fórmula de direção estão documentadas (ver `BASE_CONHECIMENTO.md` §2.8).
- O texto distingue deslocamento aparente, vento do ERA5 e trajetória de modelo.
- As limitações (escala de grade, nível atmosférico, perspectiva) aparecem junto dos resultados.

**Prompt sugerido**
```
/speckit-specify Integrar dados do Copernicus ERA5 às observações da pluma: escolher e registrar produto (níveis únicos ou de pressão), variáveis (u, v, temperatura), unidades, resolução, período e método de associação (célula mais próxima ou interpolação); baixar de forma reproduzível pela API do CDS sem versionar credenciais; converter horários para UTC e associar cada intervalo do vídeo ao dado correspondente; projetar o deslocamento aparente para direções no plano usando o azimute da câmera, com as hipóteses declaradas; comparar direções com o vetor (u, v), documentando a convenção de sinais; apresentar compatibilidade como associação, não causalidade, com as limitações de escala de grade e perspectiva. Seguir docs/ROTEIRO.md (etapa 005) e a constituição.
```

---

## 006 — Super-resolução (opcional)

**Objetivo**: responder à pergunta 5 do §2 — a SR melhora a detecção ou a segmentação sem criar erros?

**Quando fazer**: só se a pluma ocupar poucos pixels em parte relevante dos quadros.

**Escopo**
- Aplicar um método (ex.: Real-ESRGAN) mantendo o vínculo original ↔ ampliada.
- Rodar detector e SAM nas mesmas imagens de teste com e sem SR; comparar métricas.
- Inspecionar bordas e detalhes artificiais, sobretudo em plumas brancas (artefatos conhecidos).

**Princípios**: I, II, V. **Guia**: §5.

**Critérios de aceite**: comparação pareada no teste; a decisão de usar ou não SR é justificada com
os números e com exemplos visuais de artefatos.

**Prompt sugerido**
```
/speckit-specify Avaliar a super-resolução (ex.: Real-ESRGAN) como pré-processamento: gerar versões ampliadas mantendo o vínculo com a imagem original, executar o detector YOLO e a segmentação SAM nas mesmas imagens de teste com e sem super-resolução, comparar métricas de forma pareada e inspecionar bordas e detalhes artificiais, especialmente em plumas brancas, para decidir com justificativa se a super-resolução entra no pipeline. Seguir docs/ROTEIRO.md (etapa 006) e a constituição.
```

---

## Depois das specs

- Relatório final: responder cada pergunta de pesquisa com os resultados do teste e as limitações.
- Conferir os oito portões de qualidade da constituição em cada etapa concluída.
- Registrar cada etapa concluída na tabela "Registro do processo" do `CLAUDE.md`.
