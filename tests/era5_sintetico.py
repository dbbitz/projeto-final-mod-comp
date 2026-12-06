"""Arquivo ERA5 sintético no formato do CDS (spec 005, T006).

Campos lineares em tempo, latitude e longitude, para que a bilinear e a interpolação temporal possam
ser conferidas contra o valor analítico (SC-001). ``t`` = horas desde 2023-02-12T00:00Z.
"""

import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

REF = datetime(2023, 2, 12, tzinfo=timezone.utc)

CAMPO = {
    "u10": lambda t, la, lo: 2.0 + 0.5 * t + 4.0 * (lo + 46.5),
    "v10": lambda t, la, lo: -3.0 + 0.25 * t + 2.0 * (la + 23.5),
    "u100": lambda t, la, lo: 3.0 + 0.4 * t - 2.0 * (lo + 46.5),
    "v100": lambda t, la, lo: -4.0 - 0.2 * t + 1.0 * (la + 23.5),
    "t2m": lambda t, la, lo: 295.0 - 0.5 * t + 3.0 * (la + 23.5),
    "z": lambda t, la, lo: 9.80665 * (700.0 + 100.0 * (la + 23.5) - 50.0 * (lo + 46.5)),
}


def valor(var: str, quando: datetime, lat: float, lon: float) -> float:
    return CAMPO[var]((quando - REF).total_seconds() / 3600.0, lat, lon)


def horas_entre(inicio: datetime, fim: datetime) -> list[datetime]:
    n = int((fim - inicio).total_seconds() // 3600)
    return [inicio + timedelta(hours=k) for k in range(n + 1)]


def _gravar_nc(caminho: Path, area, horas, variaveis, tempo, lon360, lat_decrescente, expver):
    import netCDF4

    n, w, s, e = area
    lats = np.arange(s, n + 1e-9, 0.25)
    if lat_decrescente:
        lats = lats[::-1]
    lons = np.arange(w, e + 1e-9, 0.25)
    with netCDF4.Dataset(caminho, "w", format="NETCDF4") as ds:
        ds.createDimension(tempo, len(horas))
        ds.createDimension("latitude", len(lats))
        ds.createDimension("longitude", len(lons))
        vt = ds.createVariable(tempo, "i8", (tempo,))
        vt.units = "seconds since 1970-01-01"
        vt.calendar = "proleptic_gregorian"
        vt[:] = [int(h.timestamp()) for h in horas]
        ds.createVariable("latitude", "f8", ("latitude",))[:] = lats
        ds.createVariable("longitude", "f8", ("longitude",))[:] = (lons % 360) if lon360 else lons
        if expver is not None:
            ds.createVariable("expver", str, (tempo,))[:] = np.array([expver[k % len(expver)] for k in range(len(horas))], dtype=object)
        for var in variaveis:
            x = ds.createVariable(var, "f4", (tempo, "latitude", "longitude"), zlib=True)
            dados = np.empty((len(horas), len(lats), len(lons)), np.float32)
            for i, h in enumerate(horas):
                for j, la in enumerate(lats):
                    for k, lo in enumerate(lons):
                        dados[i, j, k] = valor(var, h, float(la), float(lo))
            x[:] = dados
            x.units = "K" if var == "t2m" else ("m**2 s**-2" if var == "z" else "m s**-1")


def gerar(caminho: Path, area=(-23.0, -47.0, -24.0, -46.0), horas=None,
          variaveis=("u10", "v10", "u100", "v100", "t2m", "z"), tempo="valid_time", lon360=False,
          lat_decrescente=True, expver=None, zip_dividido=False) -> Path:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if horas is None:
        horas = [h for d in (11, 12) for h in
                 horas_entre(datetime(2023, 2, d, 0, tzinfo=timezone.utc), datetime(2023, 2, d, 23, tzinfo=timezone.utc))]
    if not zip_dividido:
        _gravar_nc(caminho, area, horas, variaveis, tempo, lon360, lat_decrescente, expver)
        return caminho
    a, b = list(variaveis[:2]), list(variaveis[2:])
    pa, pb = caminho.with_suffix(".a.nc"), caminho.with_suffix(".b.nc")
    _gravar_nc(pa, area, horas, a, tempo, lon360, lat_decrescente, expver)
    _gravar_nc(pb, area, horas, b, tempo, lon360, lat_decrescente, expver)
    with zipfile.ZipFile(caminho, "w") as z:
        z.write(pa, "data_stream-oper_stepType-instant.nc")
        z.write(pb, "data_stream-oper_stepType-accum.nc")
    pa.unlink()
    pb.unlink()
    return caminho
