# Quickstart: ERA5 e P4 (spec 005)

```bash
uv sync
uv run pytest tests/unit/test_era5_*.py      # sintéticos: direções, interpolação, leitura, P4

# 1. Pedido a partir da ficha (não precisa de conta)
uv run python -m plumas era5 pedido --original fogos-arena
uv run python -m plumas era5 pedido --original caio-fixo      # recusa: sem local e sem início UTC

# 2. P4: estado "não testável" com os motivos (não precisa do ERA5)
uv run python -m plumas era5 p4 --original fogos-arena
uv run python -m plumas era5 p4 --original caio-fixo

# 3. Download (depois de seguir docs/ERA5_CDS.md)
uv run python -m plumas era5 baixar --pedido fogos-arena-<hash>
#    ou, com um arquivo baixado no navegador:
uv run python -m plumas era5 registrar --pedido fogos-arena-<hash> --arquivo ~/Downloads/<arquivo>.nc

# 4. Contexto e relatório
uv run python -m plumas era5 contexto --pedido fogos-arena-<hash>
uv run python -m plumas relatorio p4
```

**Conferências**:
- **Credenciais**: `grep -rIl -E 'key:|[0-9a-f]{8}-[0-9a-f]{4}-' data experiments configs` não acha
  nenhuma credencial (SC-006).
- **Reprodutibilidade**: repetir o passo 1 não muda o pedido, e repetir o passo 4 gera o mesmo
  contexto (SC-002).
