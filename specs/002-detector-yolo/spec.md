# Feature Specification: Detector YOLO

**Feature Branch**: `002-detector-yolo`
**Created**: 2026-12-06
**Status**: Draft
**Input**: Etapa 002 de [`docs/ROTEIRO.md`](../../docs/ROTEIRO.md) (prompt sugerido): treinar e avaliar um detector YOLO para a classe `pluma` usando a divisão versionada da spec 001; registrar a versão do código e do modelo, a resolução de entrada, as épocas, as sementes e os parâmetros de aumento de dados plausíveis em arquivo de configuração; comparar o treino só com os dados do projeto com o pré-treino em dados públicos; avaliar precisão, revocação e mAP apenas no conjunto de teste, separando por condição quando houver metadados; gerar figuras de anotações × predições e analisar falsos positivos nos negativos; salvar pesos e previsões com identificador de versão. Guia §6; constituição, Princípios II, V e VI.

## Clarifications

### Session 2026-12-06

- Q: Os dados públicos entram no treino nesta etapa? → A: Sim, como comparação: treinar e relatar a configuração só com os dados do projeto e a configuração com um recorte público (D-Fire), o que exige concluir a US6 da spec 001 e gerar a divisão v2 com justificativa.
- Q: Como o recorte do D-Fire entra no treino? → A: Em duas fases: treino no recorte do D-Fire e depois ajuste nos quadros do projeto partindo desses pesos; a configuração de comparação treina só nos quadros do projeto, partindo dos mesmos pesos iniciais genéricos.
- Q: Como mapear as classes do D-Fire (`smoke`, `fire`)? → A: `smoke` vira `pluma`; caixas `fire` são descartadas; imagens só com fogo entram como negativos (zero caixas), porque chama não é pluma pela definição da Etapa 0.
- Q: Qual o tamanho do recorte do D-Fire? → A: 1.000 imagens (cerca de 600 com fumaça e 400 negativas, incluindo as só com fogo), sorteadas com semente fixa, sem `PublicDataset*`, divididas 80/20 em treino e validação por grupos.
- Q: Quantas sementes por configuração? → A: 3 sementes (42, 43, 44) no treino só projeto e no ajuste; 1 semente (42) na fase D-Fire; relatório com média e amplitude entre sementes (7 treinos).

## User Scenarios & Testing *(mandatory)*

Os usuários são os integrantes do grupo, que treinam o detector, avaliam a P1 e usam as caixas
previstas como prompts do SAM na etapa 003. As prioridades usam H1–H3 para não confundir com as
perguntas de pesquisa P1–P5.

**Ponto de partida** (divisão v1 final, spec 001): treino com os grupos `caio-*` e `prototipo-*`
(cerca de 54 quadros selecionados para anotação), validação com `navio` (1 quadro) e teste com
`fogos-arena` (14 quadros, todos positivos de pirotecnia noturna) mais 50 negativos do FIgLib
(25 nuvem, 15 névoa seca, 10 céu claro). Nenhum quadro está anotado ainda.

### User Story 1 - Treinar o detector de forma reproduzível (Priority: H1)

Um integrante treina o detector da classe `pluma` com os quadros anotados do treino, a partir de um
arquivo de configuração versionado, e obtém pesos com identificador de versão e um registro completo
do experimento.

**Why this priority**: sem um detector treinado não há P1 nem prompts para o SAM (etapa 003); sem o
registro, o resultado não é reproduzível (Princípio VI).

**Independent Test**: treinar com a configuração padrão, repetir com a mesma semente e conferir que o
registro traz todos os itens do §6 e que as métricas de validação coincidem.

**Acceptance Scenarios**:

1. **Given** a divisão final e os lotes de anotação do treino e da validação validados, **When** o treino é executado com a configuração versionada, **Then** são gravados os pesos com identificador de versão e um registro com versão do código e do modelo base, resolução de entrada, épocas, semente, parâmetros de aumento de dados, divisão e lotes de anotação usados.
2. **Given** um quadro de treino sem a marca de revisado, **When** o treino é preparado, **Then** o quadro é excluído e a exclusão aparece no registro.
3. **Given** uma divisão provisória, um lote com erros de validação ou um quadro de teste entre os dados de treino, **When** o treino é solicitado, **Then** ele é recusado com a causa indicada.
4. **Given** a mesma configuração e a mesma semente, **When** o treino é repetido no mesmo ambiente, **Then** as métricas de validação coincidem (SC-002).

---

### User Story 2 - Avaliar no teste e responder à P1 (Priority: H1)

Um integrante avalia uma versão de pesos no conjunto de teste e obtém precisão, revocação e mAP@0,5,
separados por tipo visual da pluma e por origem e tipo do negativo, com a taxa de falsos positivos nos
negativos.

**Why this priority**: é a resposta à P1 e o único resultado final que pode ser relatado (Princípio II).

**Independent Test**: avaliar uma versão de pesos sobre o lote de teste anotado e conferir que todas as
métricas e estratos aparecem, com o número de quadros e caixas de cada estrato.

**Acceptance Scenarios**:

1. **Given** uma versão de pesos e o lote de teste validado, **When** a avaliação é executada, **Then** são gravados precisão, revocação e mAP@0,5 no teste, com o limiar de confiança e o de IoU usados, e o número de quadros e de caixas de referência.
2. **Given** os 50 negativos do teste, **When** a avaliação é executada, **Then** a taxa de falsos positivos (fração de negativos com ao menos uma detecção acima do limiar) e o número médio de detecções por negativo aparecem por tipo (nuvem, névoa seca, céu claro) e por origem (próprio × público).
3. **Given** um estrato com menos de 5 quadros, **When** o relatório é gerado, **Then** os valores desse estrato aparecem marcados como descritivos, sem comparação entre estratos.
4. **Given** uma avaliação já registrada para a mesma versão de pesos, **When** o teste é consultado de novo, **Then** a nova consulta é registrada e numerada, para que o número de consultas ao teste fique auditável.

---

### User Story 3 - Inspecionar acertos e erros (Priority: H1)

Um integrante gera figuras com as anotações e as predições sobrepostas e classifica os erros, como
pede o §6 do guia.

**Why this priority**: a inspeção visual é obrigatória pelo Princípio V e explica as métricas, que são
frágeis com poucos quadros.

**Independent Test**: gerar as figuras para uma avaliação e conferir que cada quadro de teste aparece
com caixas de referência e previstas e que cada caixa está classificada.

**Acceptance Scenarios**:

1. **Given** uma avaliação no teste, **When** as figuras são geradas, **Then** cada quadro de teste mostra as caixas de referência e as previstas (com escore), em cores distintas, e cada caixa recebe a classe verdadeiro positivo, falso positivo ou falso negativo.
2. **Given** os negativos com falsos positivos, **When** as figuras são geradas, **Then** há uma folha com todos eles agrupados por tipo de negativo, para a análise de confusões com nuvem, névoa e céu.
3. **Given** a inspeção concluída, **When** o grupo registra observações, **Then** elas ficam ligadas à versão de pesos e à avaliação, com data.

---

### User Story 4 - Comparar o uso de dados públicos no treino (Priority: H1)

Um integrante compara o detector treinado só com os dados do projeto com um detector que usa um
recorte de dados públicos, nas mesmas condições de avaliação.

**Why this priority**: o treino tem só dois grupos e a validação um quadro; dados públicos podem ser a
diferença entre um detector útil e um que não generaliza, e a comparação entra no relatório da P1
(clarificação de 2026-12-06). A H1 a H3 podem ser feitas antes, só com os dados do projeto.

**Independent Test**: treinar as duas configurações com as mesmas 3 sementes e o mesmo protocolo e
conferir que ambas aparecem lado a lado no relatório, com o recorte público documentado.

**Acceptance Scenarios**:

1. **Given** as duas configurações registradas antes de qualquer consulta ao teste, **When** ambas são avaliadas, **Then** as métricas no teste das duas aparecem no relatório, sem escolher a vencedora pelo teste.
2. **Given** um recorte público, **When** ele entra no treino, **Then** a origem, a licença, a data de acesso, a conversão de rótulos e a verificação de quase-duplicatas contra o teste ficam registradas, e nenhum positivo público entra no teste.
3. **Given** a divisão v2 com o recorte público, **When** a configuração só com os dados do projeto é treinada, **Then** ela usa exatamente os mesmos quadros do projeto que a v1 tinha no treino, e o teste é idêntico nas duas versões da divisão.
4. **Given** quadros públicos reservados para a validação na divisão v2, **When** o limiar e a época são escolhidos, **Then** a escolha usa só a validação e vale para as duas configurações (FR-009).

---

### User Story 5 - Gerar previsões versionadas para as etapas seguintes (Priority: H2)

Um integrante gera as caixas previstas por uma versão de pesos para todos os quadros extraídos, para
servirem de prompts ao SAM (etapa 003) e à análise temporal (etapa 004).

**Why this priority**: a etapa 003 depende dessas caixas, mas o detector precisa existir antes.

**Independent Test**: gerar as previsões e conferir que cada quadro tem suas caixas (ou nenhuma), a
versão dos pesos e o subconjunto de origem.

**Acceptance Scenarios**:

1. **Given** uma versão de pesos, **When** as previsões são geradas, **Then** cada quadro extraído recebe suas caixas em pixels e em fração da imagem (aparentes), com escore, a versão dos pesos, o limiar usado e o subconjunto do quadro (treino, validação ou teste).
2. **Given** um quadro de treino ou validação, **When** sua previsão é usada nas etapas seguintes, **Then** ela vem marcada como dentro da amostra, para não ser tratada como avaliação independente.
3. **Given** previsões já gravadas para uma versão de pesos, **When** são geradas de novo, **Then** as previsões anteriores não são sobrescritas.

### Edge Cases

- **Quadro sem detecção**: registrar como lacuna (zero caixas), não omitir; a etapa 004 precisa das lacunas.
- **Caixas sobrepostas previstas para a mesma pluma**: a supressão de não máximos fica registrada na configuração; caixas que sobram contam como falsos positivos na avaliação.
- **Pluma fundida** (`fundida = sim`): a referência é uma caixa só; várias caixas previstas dentro dela geram um acerto e falsos positivos. O relatório separa as métricas de quadros com e sem plumas fundidas.
- **Aumento de dados com espelhamento horizontal**: permitido no treino, mas nenhuma imagem aumentada é gravada nem usada em análises de direção (P3, P4).
- **Validação com um quadro**: na divisão v1, escolhas que dependeriam da validação (limiar, época final) seguem a regra padrão do FR-009, e a limitação é declarada; na v2, a validação ganha cerca de 200 imagens do D-Fire, mas elas não são do domínio do teste, e isso também é declarado.
- **Treino sem anotações suficientes**: com menos quadros revisados do que o mínimo da configuração, o treino é recusado.
- **Ambiente sem GPU**: o treino deve ser viável no processador da estação do grupo; o tempo de treino fica registrado.
- **Imagem do D-Fire com fogo e fumaça**: só as caixas `smoke` viram `pluma`; a chama fica sem caixa, como no vídeo de fogos, em que clarões e faíscas não recebem caixa (`docs/GUIA_ANOTACAO.md`).
- **Negativo público com fumaça percebida só na inspeção**: o negativo é marcado como descartado (spec 001), e a avaliação é refeita com a lista corrigida, registrando a mudança.

## Requirements *(mandatory)*

### Functional Requirements

**Treino**

- **FR-001**: O treino DEVE usar apenas quadros dos subconjuntos de treino e validação da divisão final mais recente, com anotações de lotes validados e marcados como revisados; quadros do teste NUNCA entram no treino nem nas escolhas de configuração.
- **FR-002**: Toda configuração de treino DEVE ficar num arquivo versionado com: versão do código e do pacote de detecção, modelo base e seus pesos iniciais, resolução de entrada, épocas, tamanho do lote, semente, otimizador e parâmetros de aumento de dados.
- **FR-003**: O aumento de dados DEVE se limitar a variações plausíveis (§6): mudanças moderadas de brilho, contraste, saturação, escala e translação e espelhamento horizontal. Rotações grandes, espelhamento vertical e mosaicos que criem cenas impossíveis ficam desligados, ou sua ativação é justificada no registro.
- **FR-004**: Cada treino DEVE gravar um registro com: configuração efetiva, versão da divisão, lotes de anotação, quadros usados e excluídos (com o motivo), versões do código e das bibliotecas, ambiente (processador ou GPU), duração e métricas de validação por época.
- **FR-005**: Os pesos DEVEM receber um identificador de versão único e estável, ligado ao registro do treino que os produziu.
- **FR-006**: O treino DEVE ser recusado se a divisão for provisória, se algum lote tiver erros de validação, se algum quadro do teste aparecer entre os dados de treino ou se houver menos quadros revisados que o mínimo da configuração.

**Avaliação (P1)**

- **FR-007**: As métricas finais DEVEM vir só do conjunto de teste: precisão, revocação e mAP@0,5 (com mAP@0,5:0,95 como complemento), com o limiar de confiança, o limiar de IoU e o número de quadros e caixas de referência.
- **FR-008**: A avaliação DEVE informar a taxa de falsos positivos nos negativos (fração de negativos com ao menos uma detecção acima do limiar) e o número médio de detecções por negativo, separados por tipo de negativo (nuvem, névoa seca, céu claro) e por origem (próprio × público).
- **FR-009**: O limiar de confiança e a época final DEVEM ser fixados antes da consulta ao teste. Padrão: limiar de confiança 0,25 e pesos da última época, já que a validação tem um quadro. Se a validação passar a ter ao menos 20 quadros (por exemplo, numa divisão v2), o limiar pode ser escolhido nela pelo maior F1, e a regra usada fica registrada.
- **FR-010**: As métricas DEVEM ser separadas, quando houver referência, por `tipo_visual`, por `fundida` e por condição de captura registrada na ficha (iluminação, câmera estável); estratos com menos de 5 quadros são marcados como descritivos.
- **FR-011**: A avaliação DEVE informar a incerteza das métricas principais (por exemplo, intervalo por reamostragem de quadros) e declarar que os positivos do teste vêm de um único vídeo curto de pirotecnia noturna (Princípio VII).
- **FR-012**: Toda consulta ao teste DEVE ser registrada e numerada por versão de pesos; configurações comparadas no relatório DEVEM estar registradas antes da primeira consulta ao teste.

**Inspeção (§6, Princípio V)**

- **FR-013**: Para cada avaliação, DEVEM ser geradas figuras de todos os quadros de teste com caixas de referência e previstas sobrepostas, em cores distintas, com o escore de cada previsão e a classificação de cada caixa (verdadeiro positivo, falso positivo, falso negativo).
- **FR-014**: DEVE haver uma folha com todos os negativos que receberam falso positivo, agrupados por tipo de negativo, e uma folha com os falsos negativos.
- **FR-015**: As observações da inspeção DEVEM ser registradas com data e ligadas à versão de pesos e à avaliação.

**Dados públicos (H4, clarificação de 2026-12-06)**

- **FR-016**: Um recorte público usado no treino DEVE registrar origem, licença, data de acesso e conversão de rótulos, excluir itens de terceiros que possam coincidir com o teste e passar pela verificação de quase-duplicatas contra todo o teste antes de ser aceito; isso exige uma nova versão da divisão com justificativa (FR-015 da spec 001).
- **FR-017**: A comparação DEVE ter duas configurações, partindo dos mesmos pesos iniciais genéricos do modelo base: (a) **só projeto**: treino só nos quadros do projeto; (b) **D-Fire + ajuste**: primeira fase no recorte do D-Fire e segunda fase de ajuste nos quadros do projeto, partindo dos pesos da primeira fase. A fase de ajuste de (b) e o treino de (a) DEVEM usar a mesma resolução, épocas, semente, aumento, limiar e regra de escolha da época, e as duas configurações DEVEM ser relatadas no mesmo teste. Os pesos da primeira fase recebem versão própria e também são avaliados na validação.
- **FR-023**: A divisão v2 DEVE manter o teste da v1 sem mudança e os grupos do projeto nos mesmos subconjuntos; o recorte público é dividido em treino e validação por grupos (quase-duplicatas agrupadas), e uma parte dele PODE reforçar a validação, que hoje tem um quadro.
- **FR-024**: Os pré-requisitos da comparação são a conclusão da US6 da spec 001 (tarefas T050–T052) e a finalização da divisão v2; sem eles, a configuração com dados públicos é recusada.
- **FR-025**: Na conversão do D-Fire, a classe `smoke` DEVE virar `pluma`, as caixas `fire` DEVEM ser descartadas, e imagens que só tinham `fire` DEVEM entrar como negativos (zero caixas); as imagens sem nenhuma classe também entram como negativos. A conversão registra as contagens de cada caso.
- **FR-026**: O recorte do D-Fire DEVE ter 1.000 imagens, cerca de 600 com `smoke` e 400 negativas (sem classe ou só com `fire`), sorteadas com semente fixa e sem as imagens `PublicDataset*`; depois da verificação de quase-duplicatas, o recorte é dividido 80/20 em treino e validação por grupos. Tamanho, proporção e semente ficam na configuração.
- **FR-027**: O treino só projeto e a fase de ajuste DEVEM ser rodados com 3 sementes (42, 43, 44), e a fase no D-Fire, com 1 semente (42), da qual partem os 3 ajustes. O relatório DEVE trazer, por configuração, a média e a amplitude (mínimo–máximo) entre sementes de cada métrica, além das métricas de cada semente; diferenças entre configurações menores que a amplitude entre sementes são relatadas como inconclusivas.

**Previsões (H5)**

- **FR-018**: As previsões DEVEM ser gravadas por versão de pesos para todos os quadros extraídos, com caixas em pixels e em fração da imagem (medidas aparentes, Princípio III), escore, limiar, subconjunto e marca de "dentro da amostra" para treino e validação.
- **FR-019**: Previsões e avaliações existentes NUNCA são sobrescritas; uma nova execução gera uma nova versão.
- **FR-020**: Quadros sem detecção DEVEM constar nas previsões com zero caixas.

**Reprodutibilidade**

- **FR-021**: Treino, avaliação, figuras e previsões DEVEM ser executáveis por comandos documentados, com configuração em arquivo versionado e registro de execução, seguindo o padrão da spec 001.
- **FR-022**: O espelhamento horizontal DEVE ficar restrito ao treino; nenhuma imagem aumentada é gravada nos dados derivados nem usada fora do treino.

### Key Entities *(include if feature involves data)*

- **Configuração de treino**: arquivo versionado com modelo base, resolução, épocas, lote, semente, otimizador, aumento de dados, limiar de confiança, regra de escolha da época e mínimo de quadros revisados.
- **Conjunto de treino montado**: lista dos quadros de treino e validação com seus rótulos, derivada da divisão e dos lotes de anotação; registra os excluídos e o motivo.
- **Versão de pesos**: identificador, arquivo de pesos com hash, registro do treino, configuração, divisão e lotes usados, e os pesos de partida (genéricos ou de uma fase anterior), formando uma cadeia rastreável.
- **Avaliação**: versão de pesos, número da consulta ao teste, limiares, métricas gerais e por estrato, incertezas, contagens e caminhos das figuras.
- **Previsão**: por quadro, as caixas (pixels e fração da imagem), escores, versão de pesos, limiar, subconjunto e marca de dentro da amostra.
- **Observação de inspeção**: texto, data, autor do registro, versão de pesos e avaliação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % dos treinos registrados têm todos os itens exigidos pelo §6 (versão do código e do modelo, resolução, épocas, semente, aumento de dados) e a divisão e os lotes usados.
- **SC-002**: Repetir um treino com a mesma configuração e semente, no mesmo ambiente, reproduz as métricas de validação com diferença absoluta ≤ 0,01; se o ambiente não permitir determinismo total, a diferença observada fica documentada.
- **SC-003**: Nenhum quadro do teste (ou quase-duplicata dele) aparece nos dados de treino ou validação de qualquer versão de pesos, conferido automaticamente a cada treino.
- **SC-004**: A avaliação relata P1 completa: precisão, revocação e mAP@0,5 no teste, taxa de falsos positivos por tipo de negativo e por origem, incertezas e contagens por estrato.
- **SC-005**: 100 % dos quadros de teste têm figura de inspeção, e 100 % das caixas (referência e previstas) estão classificadas como acerto, falso positivo ou falso negativo.
- **SC-006**: 100 % dos quadros extraídos têm previsão registrada (inclusive os com zero caixas) para cada versão de pesos publicada para a etapa 003.
- **SC-007**: Na estação do grupo, sem GPU, o treino só com dados do projeto termina em até 2 horas, e a primeira fase no recorte do D-Fire, em até 4 horas.
- **SC-008**: O número de consultas ao teste por versão de pesos fica registrado, e nenhuma escolha de configuração, limiar ou época é feita depois da primeira consulta.
- **SC-009**: O relatório da P1 traz as duas configurações (só dados do projeto × D-Fire + ajuste) lado a lado, com as mesmas métricas, estratos e incertezas, e com as 3 sementes de cada uma.

## Assumptions

- **Anotação antes do treino**: o grupo anota no CVAT os quadros selecionados do treino, da validação e do teste, seguindo `docs/GUIA_ANOTACAO.md`; esta etapa não substitui essa anotação.
- **Ambiente**: a estação do grupo não tem GPU disponível (conferido em 2026-12-06), tem 16 núcleos e cerca de 7 GB de memória. Isso favorece um modelo base pequeno e resolução de entrada de 640 px, compatível com o critério da P5 (spec 001).
- **Versão do detector**: a família YOLO e o modelo base são escolhidos no plano e fixados com versão (decisão em aberto no `CLAUDE.md`); a licença do pacote escolhido fica registrada.
- **Métricas sem limiar**: o mAP não depende do limiar de confiança; precisão e revocação usam o limiar fixado no FR-009.
- **Estratificação limitada**: os positivos do teste são todos de pirotecnia noturna com câmera na mão; os estratos por tipo visual e condição terão poucos quadros, e a comparação entre condições fica descritiva. Novos vídeos próprios entram por nova versão da divisão sem mudar este desenho.
- **Domínio dos negativos**: os negativos públicos são diurnos, de câmeras fixas na Califórnia; a taxa de falsos positivos neles não representa a cena noturna do vídeo próprio e é relatada separada por origem.
- **Previsões dentro da amostra**: previsões em quadros de treino servem às etapas 003 e 004 (por exemplo, o piloto exploratório da P3 em `caio-fixo`), sempre marcadas como dentro da amostra.
- **Fora do escopo**: segmentação (003), rastreamento e análise temporal (004), super-resolução (006) e qualquer medida física.
