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

## 8. Revisão das máscaras do SAM (spec 003, FR-014)

As máscaras do SAM são **propostas**, não verdade de referência (Princípio V). Cada proposta tem um
status em `data/masks/<execucao>/revisao.yaml`. Só as aceitas ou corrigidas geram atributos.

### Quando aceitar, corrigir ou rejeitar

- **aceita**: o contorno segue a parte visível da pluma. Pequenas diferenças na franja não pedem
  correção.
- **corrigida**: a pluma está lá, mas a máscara erra de forma que mudaria área, centroide ou
  orientação. Exemplos: inclui um trecho grande de céu ou de fonte, perde um ramo da pluma ou vaza
  para fora da caixa. A correção é desenhada no CVAT.
- **rejeitada**: não há pluma (`nao_e_pluma`), ou a máscara não tem conserto razoável
  (`mascara_inutilizavel`). O motivo é obrigatório; `outro` exige uma `nota`.

### Franja translúcida (lição 10 do protótipo)

A borda difusa da pluma não tem limite objetivo. Não corrija só para ganhar ou perder alguns pixels
de franja. Corrija quando a franja incluída ou excluída mudaria visivelmente a forma.

### Fluxo

1. Gere as figuras e as folhas de contatos com `plumas sam figuras --execucao <id>`. As propostas
   com alerta (`vazia`, `vazamento`, `criterio_fallback`, `truncada`) aparecem primeiro, marcadas
   com `!`.
2. Edite `status`, `motivo` e `nota` em `revisao.yaml`. Não mexa nos campos carimbados.
3. Rode `plumas sam revisar --execucao <id> --revisor <nome>`. O comando valida o arquivo, carimba
   revisor e data, guarda o histórico e mostra o resumo. Se houver erro, nada é gravado.
4. Exporte as marcadas como `corrigida` com `plumas sam exportar-cvat --execucao <id>`. Importe o
   zip numa tarefa do CVAT como pré-anotação e corrija.
5. Exporte do CVAT em *Segmentation mask 1.1* e importe com
   `plumas sam importar-correcoes --execucao <id> --zip <arquivo> --revisor <nome>`. Cada máscara
   é casada com a proposta de maior sobreposição no mesmo quadro. Os casamentos ambíguos ou ausentes
   são listados e não são importados. A proposta original fica intacta.

Uma proposta `corrigida` sem correção importada conta como pendente.

## 9. Máscaras de referência para a P2 (spec 003, FR-019a e FR-020)

> **Suspenso em 2026-12-06**: o grupo decidiu não anotar máscaras de referência, e a P2 avalia só a
> consistência da segmentação. Esta seção fica como registro, para o caso de a decisão mudar.

As referências medem a qualidade do SAM. Por isso, são desenhadas **sem ver as propostas**.

- **Quadros**: só os listados em `data/annotations/mascaras/sorteio.yaml`, gravado por
  `plumas sam importar-referencias --sortear`. Faça o commit do sorteio antes de anotar.
  - `ajuste`: 10 quadros de treino e validação, para escolher o critério.
  - `avaliacao`: os quadros do teste do projeto.
  - `dupla`: 5 quadros do teste, anotados por **outro** integrante.
- **Rótulos** (polígonos ou pincel no CVAT):
  - `pluma`: a parte visível da pluma.
  - `incerto`: a franja sem limite objetivo e os trechos em que não dá para decidir. Esses pixels
    ficam fora das métricas. Desenhe `incerto` **por cima** de `pluma`, porque o CVAT exporta uma
    só classe por pixel (a da forma de cima).
- **Proibido**:
  - abrir as figuras, as folhas ou as máscaras do SAM antes de terminar a referência;
  - na dupla, ver a referência do primeiro anotador.
- **Importação**: exporte em *Segmentation mask 1.1* e rode
  `plumas sam importar-referencias --zip <arquivo> --lote <nome> --funcao ajuste|avaliacao|dupla
  --anotador <nome>`. Quadros fora do sorteio ou do subconjunto da função são recusados. Lotes não
  são sobrescritos.
