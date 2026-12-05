# Feature Specification: Dados, metadados e divisão

**Feature Branch**: `001-dados`
**Created**: 2026-12-01
**Status**: Draft
**Input**: Etapa 001 de [`docs/ROTEIRO.md`](../../docs/ROTEIRO.md): organizar os dados originais e derivados, registrar metadados, extrair quadros, detectar quase-duplicatas, definir a divisão agrupada, integrar dados públicos opcionais, definir a anotação e o critério de pluma pequena.

## Clarifications

### Session 2026-12-05

- Q: Como o teste terá negativos, se não há negativos próprios? → A: Aceitar negativos públicos (ex.: quadros sem fumaça do FIgLib) no teste, marcados como não próprios; positivos públicos continuam fora do teste.
- Q: Como anotar fumaça de várias fontes que se funde (ex.: vídeo de fogos)? → A: Uma caixa envolvendo toda a fumaça fundida, com atributo `fundida`; caixas separadas só quando houver espaço sem fumaça entre as plumas.
- Q: Algum arquivo de `media/`, além de `video-fogos.MP4`, é de autoria do grupo? → A: Nenhum; todos são de terceiros e ficam fora do teste.
- Q: Os padrões propostos (2 quadros/s; pHash Hamming ≤ 6; 80/20 por grupos; CVAT + YOLO; YAML/JSON; pluma pequena < 32 px com P5 se ≥ 20 %) ficam fixados? → A: Sim, todos confirmados.

## User Scenarios & Testing *(mandatory)*

Os usuários são os integrantes do grupo, que preparam os dados e executam as etapas 002 a 006.
As prioridades das histórias usam H1–H3 para não confundir com as perguntas de pesquisa P1–P5.

### User Story 1 - Catalogar originais com metadados (Priority: H1)

Um integrante adiciona um vídeo ou imagem, registra seus metadados e obtém um relatório do que falta e de quais usos (treino, teste, P3, P4) o arquivo permite.

**Why this priority**: sem origem conhecida, nenhuma medida pode ser verificada (Princípio I).

**Independent Test**: catalogar os três vídeos e as quatro imagens de `media/` e conferir integridade, lacunas e usos permitidos.

**Acceptance Scenarios**:

1. **Given** um arquivo novo, **When** é catalogado, **Then** recebe identificador, resumo de integridade e ficha de metadados, e o original permanece idêntico byte a byte.
2. **Given** um campo obrigatório desconhecido, **When** a ficha é validada, **Then** ele consta como desconhecido, sem valor inventado, e os usos que dependem dele são bloqueados.
3. **Given** um original alterado após a catalogação, **When** a integridade é conferida, **Then** o processamento para e o arquivo é indicado.

---

### User Story 2 - Extrair quadros rastreáveis (Priority: H1)

Um integrante extrai quadros a uma taxa configurável, e cada quadro pode ser ligado ao vídeo e ao instante de origem.

**Why this priority**: todas as etapas seguintes consomem quadros, e as de tempo e vento dependem do instante.

**Independent Test**: extrair duas vezes um vídeo com a mesma configuração e comparar os resultados.

**Acceptance Scenarios**:

1. **Given** um vídeo com início em UTC conhecido, **When** os quadros são extraídos, **Then** cada um registra vídeo, índice, tempo decorrido, instante UTC e transformações.
2. **Given** um vídeo sem horário de início, **When** os quadros são extraídos, **Then** o tempo decorrido é registrado e o instante UTC fica desconhecido.
3. **Given** a mesma entrada e configuração, **When** a extração é repetida, **Then** quadros e registros são idênticos.

---

### User Story 3 - Definir a divisão sem vazamento (Priority: H1)

Um integrante gera a divisão por grupos e recebe a prova de que nenhum grupo ou par quase idêntico cruza subconjuntos.

**Why this priority**: a avaliação em dados independentes é inegociável (Princípio II).

**Independent Test**: usar um conjunto com um vazamento proposital e verificar que a divisão é recusada.

**Acceptance Scenarios**:

1. **Given** itens do mesmo evento, **When** a divisão é gerada, **Then** todos ficam no mesmo subconjunto.
2. **Given** um par quase idêntico em subconjuntos diferentes, **When** a verificação roda, **Then** a divisão é recusada e o par é listado.
3. **Given** que não há vídeo próprio catalogado, **When** se tenta finalizar a divisão, **Then** ela fica provisória e o teste não é preenchido com outro material.

---

### User Story 4 - Preparar a anotação (Priority: H2)

Um integrante anota caixas e atributos seguindo regras únicas e valida os rótulos antes do treino.

**Why this priority**: o detector depende dos rótulos, mas a anotação manual ocorre depois desta etapa.

**Independent Test**: anotar uma amostra com positivos e negativos e validar o resultado.

**Acceptance Scenarios**:

1. **Given** uma amostra anotada, **When** é validada, **Then** caixas fora da imagem, classes ou atributos desconhecidos são apontados.
2. **Given** uma imagem negativa revisada, **When** é exportada, **Then** é distinguível de uma imagem ainda não anotada.

---

### User Story 5 - Decidir se P5 entra (Priority: H3)

Um integrante consulta a distribuição das áreas das caixas e aplica o critério de pluma pequena.

**Why this priority**: só define uma etapa opcional e depende das anotações.

**Independent Test**: aplicar o critério a caixas de tamanhos conhecidos.

**Acceptance Scenarios**:

1. **Given** caixas do teste anotadas, **When** a análise roda, **Then** informa a distribuição em pixels e em fração da imagem e se P5 entra.

---

### User Story 6 - Incluir dados públicos (Priority: H3)

Um integrante adiciona um recorte de D-Fire ou FIgLib para ampliar a variedade do treino.

**Why this priority**: melhora a generalização, mas não é necessária para a entrega mínima.

**Independent Test**: incluir um recorte pequeno e conferir origem e subconjunto.

**Acceptance Scenarios**:

1. **Given** um recorte público, **When** é incluído, **Then** registra origem, versão ou data de acesso, licença e conversão de rótulos, e seus positivos nunca entram no teste.
2. **Given** negativos públicos selecionados para o teste, **When** a divisão é gerada, **Then** ficam marcados como não próprios e nenhuma sequência de origem deles aparece no treino ou na validação.

### Edge Cases

- **Mesmo evento em arquivos diferentes**: agrupar pelo evento, mesmo com câmeras e horários distintos.
- **Evento incerto**: quando a suspeita não puder ser descartada, tratar como o mesmo grupo.
- **Taxa de quadros variável**: usar o tempo real de cada quadro, e não o índice dividido pela taxa nominal.
- **Texto sobreposto ou bordas artificiais**: registrar como condição; qualquer recorte gera um derivado.
- **Topo da pluma cortado ou câmera móvel**: registrar e bloquear o uso em P3 e P4.
- **Várias plumas na cena**: uma caixa por pluma quando houver espaço sem fumaça entre elas; se as plumas se fundirem, uma única caixa envolvendo toda a fumaça fundida, com `fundida = sim`.
- **Formato ilegível ou arquivo corrompido**: reportar sem interromper os demais.
- **Item público sem identificação de sequência**: agrupar por quase-duplicata e registrar a limitação.

## Requirements *(mandatory)*

### Functional Requirements

**Originais e metadados**

- **FR-001**: O projeto MUST separar originais em `data/raw/` e derivados em `data/derived/`; nenhum processamento pode alterar os originais.
- **FR-002**: Cada original MUST ter identificador único e resumo de integridade, verificado antes de cada processamento.
- **FR-003**: Cada ficha MUST conter fonte, autoria, licença ou permissão, data e hora em UTC, fuso original, coordenadas da câmera ou da área, incerteza da localização, azimute, inclinação, modelo da câmera, resolução, taxa de quadros, condições, posição da fonte e evento.
- **FR-004**: Valores desconhecidos MUST ser marcados explicitamente; estimativas MUST indicar método e incerteza.
- **FR-005**: A validação MUST informar os usos permitidos. O teste exige vídeo gravado pelo grupo; P3 exige câmera estável e pluma não cortada; P4 exige, além de P3, horário UTC, localização e azimute.
- **FR-006**: `media/video-fogos.MP4` MUST ser catalogado como de autoria do grupo. Os demais arquivos de `media/` MUST ser catalogados como de terceiros, com autoria e licença desconhecidas, e ficar fora do teste; podem ir para treino e validação.

**Quadros e quase-duplicatas**

- **FR-007**: A extração MUST ter taxa configurável, com padrão de 2 quadros por segundo para o detector. A sequência para análise temporal pode usar outra taxa.
- **FR-008**: Cada quadro MUST registrar original, índice, tempo decorrido, instante UTC (ou desconhecido) e todas as transformações em ordem.
- **FR-009**: Pares quase idênticos MUST ser detectados por pHash de 64 bits com limiar configurável, inicialmente distância de Hamming ≤ 6. O limiar MUST ser conferido visualmente em uma amostra antes da divisão final.
- **FR-010**: Quadros redundantes MUST poder ser excluídos da seleção para anotação, sem serem apagados.

**Divisão**

- **FR-011**: A unidade de divisão MUST ser o grupo formado por evento, sequência, local e data; itens ligados por qualquer um dos critérios de vazamento ficam juntos.
- **FR-012**: Os positivos do teste MUST vir somente de vídeo próprio. Os negativos do teste MAY vir de material próprio ou público; os públicos MUST ser marcados como não próprios, e as métricas de falsos positivos MUST ser informadas separadamente por origem. Os demais grupos MUST ir para treino e validação, com proporção-alvo de 80/20 em número de grupos e desvio informado.
- **FR-013**: A divisão MUST ser salva em arquivo versionado com versão, semente, configuração e estado (provisória ou final).
- **FR-014**: A divisão MUST ser recusada se houver grupo ou par quase idêntico entre subconjuntos.
- **FR-015**: Uma divisão final MUST NOT ser alterada; mudanças exigem nova versão com justificativa.

**Anotação, dados públicos e registro**

- **FR-016**: A anotação MUST usar CVAT, formato de caixas YOLO e classe única `pluma`.
- **FR-017**: Cada caixa MUST ter os atributos tipo visual (escura, cinza, branca, vapor, translúcida) fonte (chaminé, queimada, incêndio, veículo, navio, industrial, pirotecnia, outra, desconhecida) e fundida (sim/não), preservados em arquivo associado, pois o formato YOLO não os comporta.
- **FR-018**: Um guia de anotação MUST definir bordas translúcidas, plumas múltiplas ou fundidas, oclusão e pluma cortada, conforme a definição da Etapa 0. Plumas fundidas MUST receber uma única caixa envolvendo toda a fumaça visível, com `fundida = sim`; caixas separadas só quando houver espaço sem fumaça entre elas. Clarões e faíscas sem fumaça não são pluma.
- **FR-019**: Negativos MUST registrar o tipo (nuvem, neblina, névoa seca, poeira, reflexo, céu claro) e o estado de revisão.
- **FR-020**: Dados públicos MUST registrar origem, versão ou data de acesso, licença e conversão de rótulos. A ausência deles não pode impedir as demais funções.
- **FR-021**: Uma pluma MUST ser considerada pequena se a menor dimensão da caixa tiver menos de 32 px na imagem redimensionada à resolução de entrada do detector (padrão de 640 px no maior lado). P5 entra se pelo menos 20 % das caixas do teste forem pequenas. Esse critério é fixado antes de ver o teste.
- **FR-022**: Cada execução MUST registrar configuração, semente, versões, entradas e saídas em arquivos YAML/JSON versionados.
- **FR-023**: Medidas das caixas MUST ser rotuladas como aparentes, em pixels ou frações da imagem.

### Key Entities *(include if feature involves data)*

- **Original**: vídeo ou imagem imutável, com identificador, integridade e ficha de metadados.
- **Evento**: ocorrência física observada; reúne originais que mostram a mesma pluma.
- **Grupo**: unidade indivisível da divisão, com evento, sequência, local e data.
- **Quadro**: imagem derivada, ligada a um original e a um instante.
- **Transformação**: operação ordenada aplicada a um derivado, com parâmetros.
- **Anotação**: caixas, atributos e estado de revisão de um quadro.
- **Divisão**: versão da atribuição de grupos a treino, validação e teste.
- **Registro de execução**: configuração, semente, entradas e saídas.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % dos originais mantêm o resumo de integridade após todo o fluxo.
- **SC-002**: 100 % dos quadros têm origem, tempo e transformações registrados, com UTC sempre que o início do vídeo for conhecido.
- **SC-003**: Duas execuções com a mesma configuração produzem quadros e divisão idênticos.
- **SC-004**: Zero grupos e zero pares quase idênticos entre subconjuntos na divisão final.
- **SC-005**: 100 % dos positivos do teste têm autoria do grupo confirmada, e 100 % dos negativos públicos do teste têm origem e licença registradas.
- **SC-006**: Para os sete arquivos de `media/`, todos os campos obrigatórios desconhecidos e usos bloqueados são listados.
- **SC-007**: Todos os erros propositais de uma amostra de rótulos são apontados na validação.
- **SC-008**: A decisão sobre P5 é reproduzida a partir do critério fixado e das caixas do teste.

## Assumptions

- O vídeo próprio é `media/video-fogos.MP4` (decisão do grupo, 2026-12-05): 6,7 s, câmera na mão, sem azimute. Ele entra no teste, mas o FR-005 o bloqueia para P3 e P4. A divisão só fica final com negativos no teste (próprios ou públicos); um vídeo próprio adicional pode ser incorporado depois.
- Os arquivos de `media/` são mantidos onde estão; a catalogação gera cópias verificadas em `data/raw/`.
- `pluma-incendio-fabrica.mp4`, `video-fabrica-caio.mp4` e `novo-projeto-2-.avif` aparentam mostrar o mesmo incêndio e formam um único grupo até prova em contrário.
- `pluma-1.jpeg` e `pluma-2.jpg` são as imagens do protótipo, sem metadados, usadas só para ilustração e testes rápidos.
- Taxa de extração, limiar de pHash, proporção da divisão, CVAT, registro em YAML/JSON e critério de pluma pequena foram confirmados pelo grupo em 2026-12-05. O limiar de pHash ainda passa pela conferência visual do FR-009; qualquer mudança posterior exige justificativa registrada.
- D-Fire e FIgLib só entram no treino se o prazo permitir. Negativos públicos para o teste são necessários de qualquer forma, enquanto não houver negativos próprios. As licenças ainda precisam ser conferidas.
- **Fora do escopo**: treino, execução da anotação manual, segmentação, rastreamento, ERA5 e super-resolução.
- **Dependências**: vídeo próprio com metadados e negativos para o teste (para finalizar a divisão) e anotações (para decidir P5).
