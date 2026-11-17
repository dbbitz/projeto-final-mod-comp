# CLAUDE.md

Projeto final de **Modelagem Computacional** (UNIFESP, Profa. Raquel Lobosco): detecção e análise de plumas em vídeo com YOLO, SAM, super-resolução, análise temporal e dados meteorológicos do ERA5.

O guia oficial do projeto está em [`docs/GUIA_PROJETO.md`](docs/GUIA_PROJETO.md) (transcrição do PDF `docs/modelagem_computacional-5.pdf`). Toda decisão deve ser coerente com ele.

## Idioma

Escrever documentação, comentários e mensagens de commit em português, com acentuação correta. Identificadores de código podem ficar em inglês.

## Estrutura do repositório

```
docs/
  modelagem_computacional-5.pdf   # enunciado original
  GUIA_PROJETO.md                 # guia em Markdown (referência principal)
  BASE_CONHECIMENTO.md            # lições do protótipo SAM + referências por etapa
  flame.png                       # figura: modelo de pluma gaussiana
.specify/
  memory/constitution.md          # constituição do projeto (princípios inegociáveis)
  templates/                      # modelos do Spec Kit (spec, plan, tasks)
.claude/skills/                   # comandos /speckit-* do Spec Kit
CLAUDE.md                         # este arquivo: regras e registro do processo
```

Os princípios e portões de qualidade estão formalizados em
[`.specify/memory/constitution.md`](.specify/memory/constitution.md).

Atualize esta seção quando surgirem novas pastas (ex.: `data/`, `src/`, `notebooks/`, `experiments/`).

## Pipeline previsto (seções do guia)

1. **Dados e metadados** (§3) — gravar vídeo próprio; registrar fonte, data/hora (UTC + fuso original), localização e incerteza, câmera, resolução e condições. Incluir negativos (estruturas parecidas com pluma).
2. **Divisão dos dados** (§4) — treino/validação/teste definidos *antes* do treino, agrupados por sequência/local/data. Nunca separar quadros quase idênticos da mesma sequência entre treino e teste.
3. **Pré-processamento e super-resolução** (§5) — registrar cada transformação; manter os originais intactos; comparar com e sem super-resolução.
4. **Detector YOLO** (§6) — registrar versão do modelo/código, resolução de entrada, épocas, sementes e aumento de dados.
5. **Segmentação com SAM** (§7) — usar as caixas do YOLO como prompts; revisar as máscaras; extrair atributos aparentes (área, largura, altura, razão, centroide, orientação, fração da imagem).
6. **Análise temporal** (§8) — associar detecções entre quadros; deslocamento aparente `Δc_t = c_{t+1} − c_t` em pixels; registrar lacunas sem detecção.
7. **ERA5** (§9) — componentes `u`/`v` do vento, temperatura etc.; registrar produto, variáveis, unidades, nível, resolução, período e método de extração.
8. **Reprodutibilidade** (§10) — versionar dados, divisões, configurações, métricas, pesos e previsões.

## Regras de rigor (não violar)

- Sem calibração da câmera, medidas são **aparentes** (pixels ou proporções da imagem), nunca metros ou m/s.
- Distinguir sempre: (i) deslocamento aparente na imagem, (ii) vento do ERA5, (iii) trajetória de modelo físico.
- ERA5 está em escala de grade; não representa o microambiente local. Conferir convenções de sinal de `u`/`v` antes de comparar com o deslocamento.
- Compatibilidade de direções é evidência de associação, não de causalidade.
- Máscaras do SAM são propostas a revisar, não verdade de referência.
- Nunca sobrescrever dados originais.

## Registro do processo

Registrar aqui, em ordem cronológica, as etapas concluídas e as decisões tomadas (com data).

| Data       | Etapa | Descrição |
|------------|-------|-----------|
| 2026-11-16 | Setup | Repositório criado no GitHub (`dbbitz/projeto-final-mod-comp`, privado). Commit inicial com o PDF e a figura. |
| 2026-11-16 | Docs  | Arquivos movidos para `docs/`. Criados `docs/GUIA_PROJETO.md` (transcrição do PDF) e este `CLAUDE.md`. |
| 2026-11-16 | Constituição | Ratificada a constituição v1.0.0 (`.specify/memory/constitution.md`) com 7 princípios derivados do guia. |
| 2026-11-16 | Referências | Criado `docs/BASE_CONHECIMENTO.md`: lições do protótipo `../modelagem_comp/sam-pluma-fumaca` (SAM com caixa + pontos; C4 escolhida) e referências (D-Fire, FIgLib, SMOKE5K, SAM/SAM 2, Real-ESRGAN, SORT/ByteTrack, ERA5, Turner). Convenção u/v do ERA5 conferida. |

### Decisões em aberto

- [ ] Definir o que será considerado "pluma" e quais variações visuais entram no escopo (§1).
- [ ] Escolher as perguntas de pesquisa (§2).
- [ ] Gravar e documentar o vídeo próprio (§3.1).
- [ ] Escolher a versão do YOLO e do SAM.
- [ ] Definir a ferramenta de anotação e o formato dos rótulos.
- [ ] Definir o produto ERA5 (níveis únicos vs. níveis de pressão) e o método de associação (célula mais próxima vs. interpolação).
- [ ] Definir como registrar experimentos (ex.: planilha, MLflow, arquivos YAML/JSON versionados).

<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current plan
<!-- SPECKIT END -->
