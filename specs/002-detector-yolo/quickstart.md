# Guia rápido: Detector YOLO

Roteiro para validar a etapa 002 do início ao fim. Comandos executados na raiz do repositório.

## 0. Ambiente

```bash
df -h .                    # o plano conta com ~0,6 GB para as dependências novas
uv sync                    # instala Ultralytics e PyTorch só CPU (índice declarado no pyproject)
uv run pytest -m "not lento"
uv run pytest -m lento     # treino curto sintético (2 épocas), confere o registro e o determinismo
```

## 1. Anotação (pré-requisito, spec 001)

Anotar no CVAT os quadros selecionados do treino, da validação e do teste, seguindo
`docs/GUIA_ANOTACAO.md`, e importar e validar cada lote:

```bash
uv run python -m plumas anotacao preparar --divisao 1 --subconjunto treino
# ... anotar, exportar "CVAT for images 1.1"
uv run python -m plumas anotacao importar treino.xml --lote treino-v1
uv run python -m plumas anotacao validar --lote treino-v1
```

Repetir para `validacao` e `teste`.

## 2. Configuração só projeto (H1–H3)

```bash
uv run python -m plumas detector montar --divisao 1 --lotes treino-v1 validacao-v1
uv run python -m plumas detector treinar --configuracao projeto --conjunto <id>
uv run python -m plumas detector avaliar --versao projeto-s42-<hash> --lote-teste teste-v1
uv run python -m plumas detector inspecionar --versao projeto-s42-<hash>
```

**Esperado**:
- 3 versões de pesos (sementes 42, 43, 44) com registro completo (SC-001);
- métricas no teste com IC95, falsos positivos por tipo de negativo e estratos (SC-004);
- 64 figuras de teste e as folhas de FP e FN (SC-005);
- `montar` com um quadro do teste incluído à força (teste de integração) sai com código 2 (SC-003).

## 3. Recorte do D-Fire e divisão v2 (H4; conclui T050–T052 da spec 001)

```bash
uv run python -m plumas dfire baixar
uv run python -m plumas dfire recortar
uv run python -m plumas deduplicar
uv run python -m plumas dividir --herdar 1 --justificativa "recorte do D-Fire (spec 002, FR-023)" --finalizar
```

**Esperado**: 1.000 imagens sem `PublicDataset*`, nenhuma a distância ≤ 6 do teste; v2 com o teste
idêntico ao da v1 e os grupos do projeto nos mesmos subconjuntos.

## 4. Comparação (H4)

```bash
uv run python -m plumas detector montar --divisao 2 --lotes treino-v1 validacao-v1 --fontes dfire
uv run python -m plumas detector treinar --configuracao dfire_fase1 --conjunto <id-dfire>
uv run python -m plumas detector montar --divisao 2 --lotes treino-v1 validacao-v1 --fontes projeto
uv run python -m plumas detector treinar --configuracao dfire_ajuste --conjunto <id-projeto> --partida dfire-fase1-s42-<hash>
uv run python -m plumas detector avaliar --versao <cada versão> --lote-teste teste-v1
uv run python -m plumas relatorio p1
```

O conjunto `--fontes projeto` da v2 tem os mesmos quadros e rótulos que o da v1 (FR-023), então tem o
mesmo id: as 3 versões `projeto` da etapa 2 são reaproveitadas, e o comando `montar` confirma a
igualdade.

**Esperado**: relatório com as duas configurações × 3 sementes, média e amplitude, e diferenças
menores que a amplitude marcadas como inconclusivas (SC-009). Tempos dentro do SC-007.

## 5. Previsões para a etapa 003 (H5)

```bash
uv run python -m plumas detector prever --versao <versão escolhida para o SAM>
```

**Esperado**: 131 quadros com previsão (inclusive os sem caixas); quadros de treino e validação com
`dentro_da_amostra: true`; uma segunda execução para a mesma versão sai com código 2 (SC-006).

## 6. Reprodutibilidade (SC-002)

Repetir o treino `projeto` com a semente 42 e comparar as métricas de validação da última época:
diferença absoluta ≤ 0,01, ou a diferença documentada.
