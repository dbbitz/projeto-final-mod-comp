"""Integração com o ERA5: pedido, arquivo, contexto meteorológico e P4 (spec 005).

Nenhum módulo importa o PyTorch; ``netCDF4`` e ``cdsapi`` só são importados quando usados.
Grandezas do ERA5 têm unidades físicas (m s⁻¹, K); medidas da imagem continuam aparentes (px).
"""
