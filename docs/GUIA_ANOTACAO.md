# Guia de anotação

Regras únicas para anotar caixas de pluma no CVAT (spec 001, FR-016 a FR-019). Todo integrante segue
este guia; dúvidas novas viram uma regra aqui, com data.

## 1. O que é pluma

Pela decisão da Etapa 0 (2026-11-16): **qualquer emissão visível de gases ou fumaça a partir de uma
fonte**: chaminé, queimada, incêndio, veículo, navio, torre de resfriamento, escape industrial,
pirotecnia etc. Inclui vapor condensado e fumaça escura, cinza, branca ou translúcida.

**Não é pluma** (não recebe caixa):

- nuvens, neblina, névoa seca, poeira levantada, reflexos e céu claro;
- **clarões, faíscas e rastros luminosos sem fumaça** (fogos de artifício): só a fumaça conta;
- gases invisíveis (não detectáveis em RGB).

## 2. Configuração do CVAT

1. Crie a tarefa com as imagens de `data/derived/cvat/<versão>_<subconjunto>/`, geradas por
   `plumas anotacao preparar`. O nome de cada arquivo é o id do quadro: **não renomeie**.
2. Em *Labels → Raw*, cole o conteúdo de `data/annotations/preparo/<versão>_<subconjunto>/labels_cvat.json`.
   Isso cria:
   - o rótulo de caixa `pluma`, com três atributos de seleção;
   - o rótulo de tag `revisado`.
3. Ao terminar, exporte em **"CVAT for images 1.1"** (XML) e importe com
   `plumas anotacao importar <arquivo.xml> --lote <nome>`. **Não** exporte em "YOLO 1.1": esse formato
   perde os atributos e não distingue um negativo revisado de um quadro não anotado.

## 3. Atributos de cada caixa

Os valores são identificadores sem acento.

| Atributo | Valores | Como escolher |
|---|---|---|
| `tipo_visual` | `escura`, `cinza`, `branca`, `vapor`, `translucida` | cor ou aparência predominante dentro da caixa |
| `fonte` | `chamine`, `queimada`, `incendio`, `veiculo`, `navio`, `industrial`, `pirotecnia`, `outra`, `desconhecida` | fonte visível ou conhecida pelos metadados; na dúvida, `desconhecida` |
| `fundida` | `nao`, `sim` | `sim` quando a caixa cobre fumaça de mais de uma fonte que se misturou (seção 5) |

## 4. Tag `revisado`

- Aplique a tag `revisado` a **todo quadro concluído**, inclusive os negativos (sem caixa).
- Quadro sem a tag é tratado como **não anotado**, mesmo que tenha caixas. Ele não entra no treino nem
  na avaliação até ser revisado.
- Um negativo (quadro do FIgLib ou outro quadro sem pluma) com `revisado` e **sem caixas** é um negativo
  confirmado. Se aparecer fumaça num negativo público, não desenhe a caixa: avise o grupo para marcá-lo
  como `descartado` (`plumas negativos-publicos revisar --estado descartado`).

## 5. Regras de desenho

### Bordas translúcidas

Inclua a fumaça até onde ela ainda é **distinguível do fundo** no quadro em tamanho original (use
zoom). Não estenda a caixa para cobrir névoa difusa que não se separa do céu. Em caso de dúvida entre
duas bordas, escolha a **mais interna**.

### Plumas múltiplas ou fundidas (clarificação de 2026-12-05)

- Se houver **espaço sem fumaça** entre duas plumas, desenhe uma caixa para cada uma, com
  `fundida = nao`.
- Se as plumas **se fundem** (não há espaço sem fumaça entre elas), desenhe **uma única caixa**
  envolvendo toda a fumaça visível, com `fundida = sim`. Não tente separar colunas que se misturam:
  essa separação seria arbitrária e geraria discordância entre anotadores.
- Exemplo: em `fogos-arena`, a fumaça de vários pontos de lançamento ocupa quase todo o quadro, então
  vai uma caixa grande com `fonte = pirotecnia` e `fundida = sim`. Em `caio-fixo`, a pluma escura e a
  pluma clara aparecem separadas na base, então vão duas caixas, a menos que se fundam no quadro.

### Oclusão

Se um objeto à frente (poste, árvore, prédio) cobre parte da pluma, desenhe a caixa **como se a pluma
continuasse atrás dele**, até onde a forma visível permite inferir. Não divida a caixa em duas por
causa de um poste.

### Pluma cortada na borda

Se a pluma sai do quadro (ex.: topo cortado em `caio-fixo`), a caixa vai **até a borda da imagem**.
Não estime a parte que não aparece. O corte já está registrado na ficha do original
(`pluma_cortada = true`).

### Pluma muito pequena ou distante

Anote se a fumaça é reconhecível como pluma no quadro em tamanho original. Não descarte caixas
pequenas: elas definem a decisão da P5 (critério fixado no FR-021).

## 6. Medidas

Coordenadas e tamanhos das caixas são **aparentes**, em pixels ou fração da imagem (Princípio III da
constituição). Nunca converta para metros.

## 7. Conferência

Depois de importar um lote, rode `plumas anotacao validar --lote <nome>`. Esse comando aponta:

- caixa fora da imagem;
- caixa com largura ou altura nula;
- rótulo diferente de `pluma`;
- atributo fora da lista;
- negativo revisado com caixa;
- quadro que não existe nos manifestos.

Corrija no CVAT, exporte de novo e importe com outro nome de lote, porque lotes não são sobrescritos.
