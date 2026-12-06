# Feature Specification: Segmentação com SAM e atributos aparentes

**Feature Branch**: `003-segmentacao-sam`
**Created**: 2026-12-06
**Status**: Draft
**Input**: Etapa 003 de [`docs/ROTEIRO.md`](../../docs/ROTEIRO.md) (prompt sugerido): segmentar a pluma com SAM usando as caixas do detector YOLO (spec 002) como prompt; gerar as 3 hipóteses e escolher por critério explícito (não pelo maior escore); aplicar 1 iteração de refinamento com a máscara anterior como entrada e pós-processamento morfológico, conforme as lições do protótipo em [`docs/BASE_CONHECIMENTO.md`](../../docs/BASE_CONHECIMENTO.md) §1; comparar opcionalmente com SAM 2 propagando no vídeo; criar fluxo de revisão com status por máscara; avaliar com IoU num subconjunto anotado à mão e com métricas sem referência; extrair atributos aparentes (área, largura, altura, razão, centroide (x, y), orientação, fração da imagem) apenas de máscaras revisadas, em pixels ou proporções. Guia §7; constituição, Princípios III, V, VI e VII.

## Clarifications

### Session 2026-12-06

- Q: Com quais caixas avaliar a P2? → A: Com as duas, lado a lado: as caixas de referência isolam o segmentador e as do detector medem o pipeline; positivos perdidos pelo detector contam como máscara vazia na segunda coluna.
- Q: Quais quadros segmentar e revisar? → A: Todos os 131 quadros extraídos, inclusive os marcados como redundantes pelo pHash, para que a série temporal da etapa 004 fique completa.
- Q: Como medir a variação da própria referência? → A: 14 quadros do teste (avaliação) e 10 de treino/validação (ajuste) com um anotador; 5 quadros do teste anotados de novo, às cegas, por outro integrante; o IoU entre anotadores é o teto de referência da P2.
- Q: (revisão de 2026-12-06, após o sorteio) Manter as 29 referências manuais? → A: Não; **versão reduzida**: só os 14 quadros da avaliação são anotados. O ajuste (10 quadros) e a dupla (5) ficam fora, para reduzir o trabalho manual de ~2 h para ~1 h. Consequências: o critério de seleção é fixado de antemão (lexicográfico com os valores padrão da R4, justificado pelas lições 2, 5 e 8 do protótipo), sem comparação de variantes; o teto entre anotadores não é medido e o relatório P2 registra essa limitação.
- Q: (2026-12-06, depois da versão reduzida) Anotar as 14 referências? → A: Não; **P2 sem referências**. Nenhuma máscara é anotada à mão. A P2 passa a avaliar a **consistência** da segmentação (proporções de aceitas, corrigidas e rejeitadas na revisão; componentes, fração fora da caixa e fração da imagem; estabilidade da área entre quadros), e não a exatidão do contorno. IoU, precisão, revocação e teto entre anotadores não são medidos; o relatório declara a limitação. O critério lexicográfico continua fixado de antemão. O sorteio já gravado fica como registro histórico.
- Q: A propagação em vídeo (US5) entra nesta etapa? → A: Não; fica adiada para a etapa 004, a retomar se houver um vídeo com câmera fixa elegível para a P3. A US5 e o FR-023 ficam registrados, fora do escopo desta implementação.

## User Scenarios & Testing *(mandatory)*

Os usuários são os integrantes do grupo, que geram as máscaras, revisam cada uma, respondem à P2
("a segmentação com SAM, usando as caixas do detector, representa de forma consistente a forma
visível da pluma?") e entregam os atributos aparentes à análise temporal (etapa 004). As prioridades
usam H1–H5 para não confundir com as perguntas de pesquisa P1–P5.

**Ponto de partida**:
- **Prompts**: previsões versionadas do detector (spec 002) para os 131 quadros extraídos, com caixas em
  pixels, escore e a marca `dentro_da_amostra`. Os lotes do CVAT da spec 002 trazem as caixas de
  referência dos quadros anotados.
- **Teste**: `fogos-arena`, com 14 quadros, todos positivos de pirotecnia noturna, e 50 negativos do
  FIgLib.
- **Análise temporal**: `caio-fixo` serve de piloto exploratório da P3. Seu uso na P3 está bloqueado
  pelo FR-005 da spec 001 (topo cortado).
- **Pendências**: nenhuma máscara foi anotada à mão ainda, e o detector ainda não foi treinado.

### User Story 1 - Gerar propostas de máscara a partir das caixas (Priority: H1)

Um integrante escolhe uma fonte de caixas e um conjunto de quadros e obtém, para cada caixa, uma máscara
proposta com versão. Junto vem tudo o que a gerou: as 3 hipóteses do SAM, o critério de escolha e o
motivo, o refinamento e o pós-processamento.

**Why this priority**: sem máscaras não há revisão, atributos nem P2. É o núcleo da etapa (§7).

**Independent Test**: segmentar os quadros de um vídeo a partir de um arquivo de previsões e conferir:
- uma máscara por caixa;
- o registro da hipótese escolhida e do motivo;
- máscaras idênticas ao repetir a execução.

**Acceptance Scenarios**:

1. **Given** um arquivo de previsões da spec 002 e a configuração de segmentação versionada, **When** a segmentação é executada, **Then** cada caixa acima do limiar gera uma proposta com: as 3 hipóteses e seus escores; a hipótese escolhida e o valor do critério para cada uma; a máscara após o refinamento e após o pós-processamento; as métricas sem referência (número de componentes, fração fora da caixa, fração da imagem).
2. **Given** a hipótese de maior escore do SAM diferente da que o critério explícito escolhe, **When** a seleção é feita, **Then** vale o critério, e o registro mostra as duas (lição 2 do protótipo).
3. **Given** um quadro sem caixa acima do limiar, **When** a segmentação é executada, **Then** o quadro fica registrado como lacuna sem máscara, e nenhuma máscara é inventada (Princípio VII).
4. **Given** a mesma configuração, os mesmos quadros e as mesmas caixas, **When** a segmentação é repetida no mesmo ambiente, **Then** as máscaras saem idênticas pixel a pixel.
5. **Given** propostas já gravadas para uma combinação de caixas e configuração, **When** a segmentação é pedida de novo com a mesma combinação, **Then** nada é sobrescrito: as propostas são reaproveitadas ou a execução é recusada, com o motivo.

---

### User Story 2 - Revisar as máscaras e registrar o status (Priority: H1)

Um integrante revisa cada proposta numa figura com o quadro, a caixa, a máscara escolhida e as hipóteses
alternativas, e registra o status: `aceita`, `corrigida` (com a máscara corrigida) ou `rejeitada` (com o
motivo).

**Why this priority**: o Princípio V exige o status de revisão de cada máscara, e só máscaras validadas
geram atributos. Sem revisão, a etapa não entrega nada utilizável.

**Independent Test**: revisar as propostas de um vídeo e conferir:
- toda proposta tem status, revisor e data;
- toda correção tem a máscara corrigida;
- toda rejeição tem motivo;
- o resumo conta propostas por status.

**Acceptance Scenarios**:

1. **Given** propostas pendentes, **When** as figuras de revisão são geradas, **Then** há uma figura por proposta com o quadro original, a caixa, o contorno da máscara escolhida, as outras hipóteses e as métricas sem referência, mais folhas de contatos por vídeo para revisão rápida.
2. **Given** uma proposta com contorno errado, **When** o revisor a corrige numa ferramenta de anotação e importa a correção, **Then** a máscara corrigida fica registrada ao lado da proposta original, que não é apagada, com status `corrigida`.
3. **Given** uma proposta sobre algo que não é pluma (falso positivo do detector, nuvem, reflexo), **When** o revisor a rejeita, **Then** o motivo é escolhido de uma lista fechada (`nao_e_pluma`, `mascara_inutilizavel`, `outro`), com texto livre opcional.
4. **Given** uma proposta já revisada, **When** a segmentação é refeita com outra configuração, **Then** a revisão anterior continua valendo para a proposta antiga, e a nova proposta começa como `pendente`.
5. **Given** uma revisão feita, **When** o resumo é pedido, **Then** ele mostra as contagens e proporções de `aceita`, `corrigida`, `rejeitada` e `pendente`, por vídeo, por subconjunto e por tipo visual (métrica da P2).

---

### User Story 3 - Extrair atributos aparentes das máscaras revisadas (Priority: H2)

Um integrante extrai, de cada máscara `aceita` ou `corrigida`, a tabela de atributos aparentes que
alimenta a etapa 004. Os atributos são: área, largura, altura, razão de aspecto, centroide (x, y),
orientação e fração da imagem.

**Why this priority**: é a entrada da P3 (etapa 004). Depende da revisão (H1) e não depende da avaliação
da P2.

**Independent Test**: extrair os atributos de um vídeo revisado e conferir:
- nenhuma linha vem de máscara `pendente` ou `rejeitada`;
- toda coluna traz unidade e o termo "aparente";
- os valores batem com um cálculo manual numa máscara sintética conhecida.

**Acceptance Scenarios**:

1. **Given** máscaras `aceita` e `corrigida`, **When** os atributos são extraídos, **Then** cada máscara gera uma linha com:
   - quadro e instante no vídeo;
   - origem da máscara (automática ou corrigida);
   - área (px²) e fração da imagem;
   - largura e altura (px);
   - razão de aspecto;
   - centroide (x, y) em px e em fração da imagem;
   - orientação (graus) e número de componentes.
2. **Given** uma máscara `pendente` ou `rejeitada`, **When** os atributos são extraídos, **Then** ela não gera linha, e o quadro aparece como lacuna com o motivo (`sem_deteccao`, `pendente`, `rejeitada`).
3. **Given** uma máscara que toca a borda da imagem, **When** os atributos são extraídos, **Then** a linha leva a marca `truncada`, porque área, altura e centroide subestimam a pluma visível.
4. **Given** um quadro de um original com usos bloqueados (por exemplo, P3 bloqueada pelo FR-005 da spec 001), **When** os atributos são extraídos, **Then** a tabela leva os usos permitidos do original, para que a etapa 004 não os use sem aviso.
5. **Given** a tabela de atributos, **When** ela é lida, **Then** o cabeçalho documenta as convenções:
   - origem no canto superior esquerdo, com x para a direita e y para baixo;
   - orientação em graus, medida a partir do eixo x;
   - nenhuma unidade física (Princípio III).
   O termo `(u, v)` nunca é usado para coordenadas de imagem.

---

### User Story 4 - Avaliar a segmentação e responder à P2 (Priority: H2)

Um integrante compara as máscaras com um subconjunto anotado à mão e relata IoU, precisão e revocação,
com intervalos. Relata também as métricas sem referência e a estabilidade da área entre quadros
consecutivos.

**Why this priority**: é a resposta à P2. Depende da anotação de máscaras à mão, que é trabalho humano.

**Independent Test**: com máscaras de referência sintéticas conhecidas, conferir:
- IoU, precisão e revocação calculados à mão;
- a região marcada como incerta fica fora do cálculo;
- o relatório separa o subconjunto de ajuste do subconjunto de avaliação.

**Acceptance Scenarios**:

1. **Given** máscaras de referência anotadas à mão no subconjunto de avaliação, **When** a avaliação é executada, **Then** o relatório traz IoU, precisão e revocação por máscara, a média e o intervalo de 95 %, em duas colunas lado a lado: com as caixas de referência como prompt (mede só o segmentador) e com as caixas do detector (mede o pipeline). Positivos que o detector não encontrou contam como máscara vazia na segunda coluna e são listados à parte.
2. **Given** uma referência com pixels marcados como `incerto` (franja translúcida sem limite objetivo, lição 10 do protótipo), **When** IoU, precisão e revocação são calculados, **Then** esses pixels não contam nem como pluma nem como fundo, e o relatório informa a fração incerta de cada referência.
3. **Given** o critério de seleção, o refinamento e o pós-processamento escolhidos só com o subconjunto de ajuste, **When** o subconjunto de avaliação é consultado, **Then** a consulta é numerada e registrada, e nenhum parâmetro muda depois dela sem nova versão da configuração e sem relatar as consultas anteriores (Princípio II).
4. **Given** vídeos com quadros consecutivos segmentados, **When** a estabilidade é calculada, **Then** o relatório traz a variação relativa da área aparente entre quadros consecutivos de cada sequência, com o número de pares. Sequências com câmera móvel ficam marcadas como tais.
5. **Given** o relatório da P2, **When** ele é lido, **Then** traz as proporções de revisão (H2), as métricas sem referência por status de revisão, as limitações (um único vídeo de teste, pirotecnia noturna, referência com franja incerta) e a lista das consultas.

---

### User Story 5 - Comparar com a propagação em vídeo (Priority: H3, adiada para a etapa 004)

> **Adiada** (clarificação de 2026-12-06): fora do escopo da implementação da etapa 003. Os vídeos
> atuais não servem (câmera na mão em `fogos-arena`, topo cortado em `caio-fixo`), e o disco tem
> pouco espaço para um segundo modelo. Fica registrada para a etapa 004.

Um integrante segmenta uma sequência a partir de um único prompt no primeiro quadro com detecção,
propagando a máscara pelo vídeo. Depois compara o resultado com a segmentação quadro a quadro: na
estabilidade da área, no IoU contra a referência e no número de correções na revisão.

**Why this priority**: o roteiro a marca como opcional. Interessa à etapa 004 (máscaras coerentes no
tempo), mas fumaça translúcida e sem borda pode quebrar a premissa de "objeto" (BASE_CONHECIMENTO §2.4).

**Independent Test**: propagar numa sequência curta e conferir:
- há uma máscara por quadro, com o status de revisão próprio;
- a comparação usa os mesmos quadros e as mesmas referências da segmentação quadro a quadro.

**Acceptance Scenarios**:

1. **Given** uma sequência com câmera estável e uma caixa no primeiro quadro, **When** a propagação é executada, **Then** cada quadro recebe uma proposta marcada como "propagada", que passa pela mesma revisão (H2).
2. **Given** as duas abordagens nos mesmos quadros, **When** a comparação é feita, **Then** o relatório traz os resultados lado a lado, sem declarar vencedora uma abordagem cuja diferença seja menor que a variação entre quadros.

---

### Edge Cases

- **Caixa que toca a borda**: a pluma está cortada. A máscara é gerada, mas os atributos levam a marca `truncada`.
- **Várias caixas no mesmo quadro**:
  - cada caixa gera a sua máscara;
  - máscaras que se sobrepõem são relatadas, e a sobreposição é informada;
  - a caixa com o atributo `fundida` gera uma única máscara, também marcada como `fundida`.
- **Máscara vazia ou desprezível depois do pós-processamento** (abaixo de um tamanho mínimo da configuração): a proposta é registrada com o aviso, entra na revisão e não é descartada em silêncio.
- **Máscara que vaza muito para fora da caixa** (fração fora acima de um limiar da configuração): a proposta recebe um alerta e aparece primeiro na revisão.
- **Caixa muito pequena** (menor lado < 32 px, o critério de pluma pequena da spec 001): a proposta leva a marca `pequena`, porque a segmentação tende a falhar e a P5 pode depender disso.
- **Falso positivo do detector num negativo**: a máscara é gerada e revisada como as outras; a rejeição com `nao_e_pluma` entra no resumo.
- **Previsões de quadros de treino e validação** (`dentro_da_amostra`): podem gerar máscaras e atributos para a etapa 004, mas nunca entram na avaliação da P2.
- **Nova versão do detector**: gera um novo conjunto de propostas. As revisões e os atributos de versões anteriores continuam válidos para as respectivas propostas.
- **Correção importada que não casa com nenhuma proposta** (quadro ou caixa desconhecidos): é recusada com o motivo, e as demais correções são importadas.
- **Ambiente sem espaço para os pesos do modelo de segmentação**: a execução para antes de baixar e informa o espaço necessário, como no D-Fire.

## Requirements *(mandatory)*

### Functional Requirements

**Configuração e versionamento**

- **FR-001**: Todos os parâmetros MUST ficar num arquivo de configuração versionado:
  - modelo e versão do segmentador;
  - prompts adicionais à caixa (por exemplo, pontos automáticos);
  - critério de seleção da hipótese;
  - número de iterações de refinamento (padrão 1);
  - parâmetros do pós-processamento: fechamento, remoção de ilhas abaixo de uma fração da maior componente, preenchimento de buracos;
  - limiares de alerta.
- **FR-002**: Cada execução de segmentação MUST receber um identificador de versão derivado da fonte das caixas (versão do detector ou lote de referência) e da configuração. Propostas existentes MUST NOT ser sobrescritas.
- **FR-003**: O registro de cada execução MUST trazer:
  - versão do código e do modelo de segmentação, com o hash dos pesos;
  - fonte das caixas e configuração;
  - ambiente;
  - quadros processados;
  - duração.

**Segmentação**

- **FR-004**: A segmentação MUST usar a caixa como prompt principal e pedir as 3 hipóteses. Para cada uma, MUST registrar o escore do segmentador e o valor do critério explícito de seleção.
- **FR-005**: A hipótese MUST ser escolhida pelo critério da configuração, nunca só pelo maior escore do segmentador. O critério MUST ser fixado antes de qualquer consulta ao subconjunto de avaliação.
- **FR-006**: A segmentação MUST aplicar o número configurado de iterações de refinamento, tendo a máscara anterior como entrada (padrão 1; lição 4 do protótipo). Depois MUST aplicar o pós-processamento configurado. A máscara antes e depois de cada passo MUST ficar recuperável.
- **FR-007**: Cada proposta MUST trazer as métricas sem referência:
  - número de componentes conexas;
  - área (px²);
  - fração da máscara fora da caixa;
  - fração da imagem;
  - as marcas `truncada`, `pequena`, `fundida`, `vazia` e `vazamento`, quando se aplicarem.
- **FR-007a**: A segmentação MUST cobrir todos os quadros extraídos com previsões, inclusive os marcados como redundantes pelo pHash (spec 001). Toda proposta resultante MUST ser revisada. A redundância só importa para não contar duas vezes, na avaliação da P2, quadros quase idênticos.
- **FR-008**: Quadros sem caixa acima do limiar MUST ser registrados como lacunas, com o motivo.
- **FR-009**: O gerador automático de máscaras sem prompt MUST NOT ser usado para produzir propostas. No protótipo, nenhuma das 58 máscaras que ele gerou era a pluma (lição 3).
- **FR-010**: A segmentação MUST ser determinística no mesmo ambiente: as mesmas entradas e a mesma configuração dão as mesmas máscaras.

**Revisão**

- **FR-011**: Toda proposta MUST ter um status de revisão (`pendente`, `aceita`, `corrigida` ou `rejeitada`), com revisor, data e, se `rejeitada`, o motivo de uma lista fechada. O histórico de revisões MUST ser preservado (sem apagar decisões anteriores).
- **FR-012**: O sistema MUST gerar:
  - uma figura de revisão por proposta, com o quadro, a caixa, a máscara escolhida, as hipóteses alternativas e as métricas sem referência;
  - folhas de contatos por vídeo, com as propostas com alerta primeiro.
- **FR-013**: O sistema MUST exportar as propostas para a ferramenta de anotação do projeto (CVAT), como ponto de partida da correção, e importar as máscaras corrigidas. A máscara corrigida MUST ser guardada ao lado da proposta original, que nunca é apagada.
- **FR-014**: O critério de revisão MUST ficar documentado no guia de anotação, incluindo como tratar a franja translúcida e quando corrigir ou rejeitar, antes da primeira revisão (Princípio V; lição 10).

**Atributos**

- **FR-015**: Os atributos MUST vir só de máscaras com status `aceita` ou `corrigida`. Quando há correção, a máscara corrigida prevalece.
- **FR-016**: Cada linha de atributos MUST trazer:
  - **identificação**: quadro, instante no vídeo e original;
  - **origem da máscara**: proposta ou corrigida, e a versão;
  - **medidas**: área (px² e fração da imagem), largura e altura (px e fração), razão de aspecto, centroide (x, y) (px e fração), orientação (graus) e número de componentes;
  - **marcas**: as de FR-007 e os usos permitidos do original (spec 001).
- **FR-017**: As convenções MUST ficar documentadas na própria tabela:
  - largura e altura são as do retângulo alinhado aos eixos que envolve a máscara;
  - a orientação é a do eixo principal pelos momentos de segunda ordem, no intervalo (−90°, 90°], medida a partir do eixo x com y para baixo;
  - o centroide é a média dos pixels da máscara;
  - a origem fica no canto superior esquerdo.
  Coordenadas de imagem MUST usar `(x, y)`, nunca `(u, v)`, e toda coluna MUST indicar a unidade e o termo "aparente" (Princípio III).
- **FR-018**: Quadros sem linha de atributos MUST aparecer na tabela de lacunas, com o motivo (`sem_deteccao`, `pendente`, `rejeitada`), para que a etapa 004 não interpole em silêncio (Princípio VII).

**Avaliação (P2)**

- **FR-019** *(suspenso em 2026-12-06: P2 sem referências; o código continua aceitando referências, se o grupo mudar de ideia)*: Máscaras de referência MUST ser anotadas à mão com três classes: `pluma`, `incerto` (franja sem limite objetivo) e `fundo`. Os pixels `incerto` ficam fora de IoU, precisão e revocação.
- **FR-019a** *(suspenso em 2026-12-06, com o FR-019)*: O subconjunto de avaliação MUST ter 14 quadros (todos os positivos do teste). *(Revisado em 2026-12-06, versão reduzida.)* O ajuste (10 quadros de treino e validação) e a anotação em dobro (5 quadros) foram sorteados, mas não são anotados. Sem a dupla, o relatório MUST declarar que o teto de concordância entre anotadores não foi medido.
- **FR-020**: Os quadros com referência MUST formar dois subconjuntos fixados antes da avaliação:
  - **ajuste**: só quadros de treino e validação, usados para escolher o critério e os parâmetros *(não anotado na versão reduzida: o critério e os parâmetros são fixados de antemão, com data em `selecao.fixado_em`, antes de qualquer consulta)*;
  - **avaliação**: só quadros do teste da divisão final.
  Os parâmetros MUST NOT mudar depois de consultar a avaliação sem nova versão da configuração. As consultas MUST ser numeradas e registradas (Princípio II).
- **FR-021**: A avaliação MUST relatar IoU, precisão e revocação por máscara, com média e intervalo de 95 % por *bootstrap* de quadros, **quando houver referências** (sem elas, MUST declarar que não foram medidos). A avaliação MUST relatar também: as proporções de revisão, as métricas sem referência e a variação relativa da área aparente entre quadros consecutivos, por sequência e com o número de pares.
- **FR-021a**: A avaliação MUST ser feita com duas fontes de caixas como prompt, relatadas lado a lado:
  - **caixas de referência** do lote de teste, que medem só o segmentador;
  - **caixas do detector**, da versão escolhida no T041 da spec 002, que medem o pipeline.
  Na segunda fonte, cada referência sem caixa do detector conta como máscara vazia (IoU 0) e é listada à parte. Assim a diferença entre as duas colunas mostra o efeito do detector.
- **FR-022**: O relatório da P2 MUST declarar as limitações: tamanho do subconjunto de avaliação, domínio do teste (pirotecnia noturna, câmera na mão), fração incerta das referências e a origem das caixas usadas como prompt.

**Propagação em vídeo (adiada para a etapa 004)**

- **FR-023**: Fora do escopo desta implementação (clarificação de 2026-12-06). Se a propagação em vídeo for implementada, as máscaras propagadas MUST passar pela mesma revisão e pelas mesmas métricas. A comparação com a segmentação quadro a quadro MUST usar os mesmos quadros e referências.

### Key Entities *(include if feature involves data)*

- **Configuração de segmentação**: modelo, prompts, critério de seleção, refinamento, pós-processamento e limiares. É versionada.
- **Execução de segmentação**: identificador de versão, fonte das caixas (versão do detector ou lote de referência), configuração, ambiente, quadros e duração.
- **Proposta de máscara**: uma por caixa. Guarda as 3 hipóteses com escores e valor do critério, a escolhida, as máscaras intermediárias, as métricas sem referência e as marcas. Pertence a uma execução.
- **Revisão**: o status, o revisor, a data e o motivo de uma proposta. Guarda a máscara corrigida quando há. Tem histórico.
- **Máscara de referência**: anotação manual com as classes `pluma`, `incerto` e `fundo`. Pertence ao subconjunto de ajuste ou ao de avaliação.
- **Linha de atributos**: medidas aparentes de uma máscara revisada, com convenções, marcas e usos permitidos.
- **Lacuna**: quadro sem atributos e o motivo.
- **Consulta de avaliação**: avaliação numerada do subconjunto de avaliação, com métricas e configuração usadas.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % das linhas de atributos vêm de máscaras `aceita` ou `corrigida`. Um teste com máscaras `pendente` e `rejeitada` confirma que nenhuma delas gera linha.
- **SC-002**: Repetir a segmentação com a mesma configuração e as mesmas caixas dá máscaras idênticas em 100 % dos pixels.
- **SC-003**: Toda proposta tem, no registro, as 3 hipóteses com escore e valor do critério, a hipótese escolhida e as máscaras de cada passo. Nenhuma proposta é escolhida só pelo maior escore.
- **SC-004**: Toda coluna da tabela de atributos indica a unidade (px, px², fração ou graus) e o termo "aparente". A tabela não tem nenhuma unidade física nem o termo `(u, v)`.
- **SC-005**: Os atributos de máscaras sintéticas (retângulo, elipse girada, máscara tocando a borda) batem com os valores calculados à mão, com erro ≤ 1 px na posição e ≤ 1° na orientação.
- **SC-006**: Com as figuras e as folhas de contatos, um integrante revisa as propostas de um vídeo de 60 quadros em menos de 1 hora.
- **SC-007**: A segmentação dos 131 quadros do projeto termina em menos de 30 minutos no processador da máquina do grupo, sem GPU.
- **SC-008**: O relatório da P2 traz:
  - IoU, precisão e revocação com intervalo de 95 % *(sem referências, a declaração de que não foram medidos)*;
  - as proporções de revisão e a estabilidade da área;
  - as limitações;
  - a lista numerada das consultas à avaliação;
  - as duas colunas por fonte de caixas (referência e detector) *(só com referências)*;
  - o IoU entre os dois anotadores nos 5 quadros anotados em dobro *(só com a dupla)*.
  Nenhum parâmetro tem data de mudança posterior à primeira consulta sem uma nova versão registrada.
- **SC-009**: Todo quadro extraído aparece ou na tabela de atributos ou na de lacunas, com o motivo.

## Assumptions

- **Modelo**: o segmentador é da família SAM. A escolha entre o SAM original (usado no protótipo, `vit_b`) e o SAM 2.1 na versão para imagens fica para o plano. Ela considera:
  - o processamento só em CPU;
  - cerca de 7 GB de RAM;
  - o pouco espaço em disco: 1,6 GB livres, o que exclui modelos grandes como o `vit_h`.
- **Critério de seleção**: ponto de partida, a confirmar no subconjunto de ajuste. Ele combina pouca área fora da caixa, poucas componentes e boa cobertura da caixa, a partir das lições 1, 2, 5 e 8 do protótipo. O pós-processamento parte do usado no protótipo: fechamento com borda replicada, ilhas < 1 % da maior componente e preenchimento de buracos.
- **Ferramenta**: a correção de máscaras e a anotação das referências usam o CVAT, já adotado na spec 001, com regras novas em `docs/GUIA_ANOTACAO.md`.
- **Tamanho do subconjunto de referência**: definido na clarificação de 2026-12-06 (FR-019a): 14 + 10 quadros, com 5 anotados em dobro; reduzido no mesmo dia aos 14 quadros da avaliação.
- **Dependência da etapa 002**: a etapa depende de uma versão do detector escolhida no T041 da spec 002. Antes disso, a segmentação pode partir das caixas de referência dos lotes do CVAT, o que permite revisar e ajustar sem esperar o treino.
- **Super-resolução**: fica de fora; é a etapa 006. As caixas e as máscaras usam a resolução original dos quadros extraídos.
- **Fora do escopo**:
  - associação entre quadros e deslocamento `Δc_t` (etapa 004);
  - propagação em vídeo (US5, adiada para a 004);
  - qualquer conversão para metros;
  - uso do gerador automático de máscaras.
