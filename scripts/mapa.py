"""Mapa de círculos por municipio: jóvenes de 15 a 19 años sin escuela pública de educación media a 30 minutos a pie.

Unidades: municipio (admin2) en los 17 países que lo tienen; región (admin1) en los otros 5
(Bahamas, Belice, Barbados, Jamaica, Uruguay). Filas de la plataforma, iguales a las de CIMA
(ver scripts/coherencia_cima.py): indicador accesibilidad_geografica, a pie, educación media,
escuelas públicas, zona y quintil Total, banda le30.

- Tamaño del círculo: jóvenes sin acceso = population_base × (100 − value) / 100.
- Color: porcentaje de los jóvenes del municipio sin acceso (100 − value).
- Círculo vacío: país con menos de 70 % del universo escolar ruteado (como el gráfico de la sección 5).
- Posición: centroide del polígono más grande de la unidad (límites LAC de la plataforma).
- Fuera del mapa: municipios donde el control de calidad de coordenadas excluyó la mitad o más de sus
  escuelas públicas de educación media (include_in_spatial_indicators en la base de escuelas). Ahí el
  indicador no representa la oferta: en Tijuana entran 14 de 48 escuelas; en Ciudad de Guatemala, 0 de 61.

Segunda versión (mapa de calor): hexágonos con la suma de jóvenes sin acceso, una sola variable.

Salida: figuras/mapa_tasa.png (teléfono e impresión) y sus SVG en figuras/editables/.
Correr: uv run python scripts/mapa.py (dibuja con resultados/mapa_unidades.csv e insumos/mapa_caribe.geojson).
Con acceso a ../accessibility_platform: uv run python scripts/mapa.py --preparar regenera esos dos insumos.
"""
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PatchCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon

from comun import ANCHO_IN, IMPRESION, MOVIL, F_IND, PAIS, RAIZ, RES, TINTA, TINTA2, cobertura, estilo, guardar

LIM = RAIZ.parent / "accessibility_platform" / "data" / "bounderys" / "LAC"
F_ESC = "../accessibility_platform/data/schools/AR/LAC_schools_k12_with_context.csv"
EXCL_MAX = 0.5  # parte de escuelas públicas de educación media excluidas por el control de calidad
HEX_GRID = 70  # hexágonos a lo ancho del mapa (~1,3 grados, unos 140 km)
CALOR_CORTES = [0, 5_000, 20_000, 50_000, 1e9]
CALOR_ETIQ = ["Menos de 5 mil", "5 a 20 mil", "20 a 50 mil", "50 mil o más"]
CORTES = [0, 25, 50, 75, 100.01]
COLORES = ["#bcd5f5", "#6ea6e8", "#2a64c0", "#0b1f3f"]
ETIQUETAS = ["Menos de 25%", "25 a 50%", "50 a 75%", "75% o más"]
PT2_POR_100MIL = 170  # área del círculo en puntos² por cada 100 mil jóvenes sin acceso
EXT = (-121, -33, -56, 35)  # lon_min, lon_max, lat_min, lat_max


def unidades() -> pd.DataFrame:
    import duckdb
    f = (RAIZ / F_IND).resolve().as_posix()
    d = duckdb.sql(f"""select idgeo, isoalpha3, admin1_pcode, admin2_pcode, value, population_base
      from read_csv('{f}', header=true, quote='"', sample_size=-1)
      where indicator='accesibilidad_geografica' and mode='walking' and education_level='secalta'
        and sector='Public' and area='Total' and quintile='Total' and time_band='le30'
        and idgeo in ('admin1','admin2')""").df()
    con_adm2 = set(d.loc[d.idgeo == "admin2", "isoalpha3"])
    u = d[(d.idgeo == "admin2") | ~d.isoalpha3.isin(con_adm2)].copy()
    u["pcode"] = np.where(u.idgeo == "admin2", u.admin2_pcode, u.admin1_pcode)
    u["sin"] = u.population_base * (100 - u.value) / 100
    return u


def escuelas_qc() -> pd.DataFrame:
    """Por municipio: escuelas públicas de educación media en la base y cuántas entran al cálculo."""
    import duckdb
    f = (RAIZ / F_ESC).resolve().as_posix()
    return duckdb.sql(f"""select adm2_pcode pcode, count(*) esc_base,
        count(*) filter (where include_in_spatial_indicators) esc_calculo
      from read_csv('{f}', header=true, sample_size=-1)
      where nivel_secalta = 1 and sector = 'Public' group by 1""").df()


def _centroide(pts):
    x, y = pts[:, 0], pts[:, 1]
    a = x[:-1] * y[1:] - x[1:] * y[:-1]
    A = a.sum() / 2
    if abs(A) < 1e-12:
        return pts.mean(axis=0), 0.0
    return np.array([((x[:-1] + x[1:]) * a).sum() / (6 * A), ((y[:-1] + y[1:]) * a).sum() / (6 * A)]), abs(A)


def centroides(nivel: int, campo: str) -> dict:
    import shapefile
    sh = shapefile.Reader(str(LIM / f"level {nivel}" / f"lac-level-{nivel}.shp"), encoding="latin-1")
    i = [f[0] for f in sh.fields[1:]].index(campo)
    out = {}
    for rec, shp in zip(sh.iterRecords(), sh.iterShapes()):
        pts = np.asarray(shp.points)
        if len(pts) == 0:
            continue
        partes = list(shp.parts) + [len(pts)]
        mejor = max((_centroide(pts[partes[k]:partes[k + 1]]) for k in range(len(partes) - 1)), key=lambda t: t[1])
        out[rec[i]] = mejor[0]
    return out


def paises(tol=0.02):
    """Países de Natural Earth 1:50m (insumos/), simplificados sin deformar (Douglas-Peucker con topología).

    Devuelve dos listas de polígonos: países del estudio y el resto (vecinos, para dar contexto)."""
    import json

    from shapely.geometry import box, shape

    ESTUDIO = set(PAIS)
    marco = box(EXT[0] - 5, EXT[2] - 5, EXT[1] + 5, EXT[3] + 5)
    d = json.loads((RAIZ / "insumos" / "ne_50m_admin_0_countries.geojson").read_text(encoding="utf-8"))
    den, fue = [], []
    for f in d["features"]:
        g = shape(f["geometry"])
        if not g.intersects(marco):
            continue
        g = g.intersection(marco).simplify(tol, preserve_topology=True)
        for pol in getattr(g, "geoms", [g]):
            if pol.geom_type != "Polygon" or pol.is_empty:
                continue
            (den if f["properties"]["ADM0_A3"] in ESTUDIO else fue).append(Polygon(np.asarray(pol.exterior.coords), closed=True))
    return den, fue


FUERA, FUERA_BORDE, DENTRO = "#d9d7d1", "#b5b3ac", "#f7f6f3"  # países fuera del estudio, visibles contra el fondo


def fondo(ax, den, fue):
    ax.add_collection(PatchCollection(fue, facecolor=FUERA, edgecolor=FUERA_BORDE, linewidth=0.3, zorder=0,
                                      gid="paises_fuera_del_estudio"))
    ax.add_collection(PatchCollection(den, facecolor=DENTRO, edgecolor="#8f8d86", linewidth=0.35, zorder=1,
                                      gid="paises_del_estudio"))


def bordes(ax, den, ancho=0.35):
    """Contornos de los países del estudio por encima de los hexágonos (islas y fronteras visibles)."""
    import copy
    ax.add_collection(PatchCollection([copy.copy(q) for q in den], facecolor="none", edgecolor="#4a4944",
                                      linewidth=ancho, zorder=3))


def area_pt2(sin):
    return sin / 100_000 * PT2_POR_100MIL


def dibujar(u: pd.DataFrame):
    estilo()
    alto_mapa = ANCHO_IN * (EXT[3] - EXT[2]) / (EXT[1] - EXT[0])
    leyenda = 2.15
    fig = plt.figure(figsize=(ANCHO_IN, alto_mapa + leyenda))
    alto = alto_mapa + leyenda
    ax = fig.add_axes([0, leyenda / alto, 1, alto_mapa / alto])
    fondo(ax, *paises())
    u = u.sort_values("sin", ascending=False)
    k = np.digitize(100 - u.value, CORTES) - 1
    color = np.array(COLORES)[k]
    vacio = u.bajo70.values
    ax.scatter(u.lon[~vacio], u.lat[~vacio], s=area_pt2(u.sin[~vacio]), c=color[~vacio],
               edgecolors="white", linewidths=0.3, zorder=2)
    ax.scatter(u.lon[vacio], u.lat[vacio], s=area_pt2(u.sin[vacio]), facecolors="none",
               edgecolors=color[vacio], linewidths=1.0, zorder=3)
    ax.set_xlim(*EXT[:2])
    ax.set_ylim(*EXT[2:])
    ax.set_aspect("equal")
    ax.axis("off")
    ref = [10_000, 50_000, 100_000]
    h2 = [Line2D([], [], ls="", marker="o", markersize=np.sqrt(area_pt2(v)), markerfacecolor="none",
                 markeredgecolor=TINTA2) for v in ref]
    fig.legend(h2, ["10 mil", "50 mil", "100 mil"], loc="upper left", bbox_to_anchor=(0.02, leyenda / alto),
               ncol=3, alignment="left", title="Jóvenes sin acceso, por municipio", title_fontsize=11,
               handletextpad=0.3, columnspacing=1.2)
    h1 = [Line2D([], [], ls="", marker="o", markersize=8, markerfacecolor=c, markeredgecolor="white") for c in COLORES]
    fig.legend(h1, ETIQUETAS, loc="upper left", bbox_to_anchor=(0.02, (leyenda - 0.72) / alto), ncol=2,
               alignment="left", title="Parte de los jóvenes sin acceso", title_fontsize=11, handletextpad=0.3,
               columnspacing=1.0, labelspacing=0.3)
    hv = [Line2D([], [], ls="", marker="o", markersize=8, markerfacecolor="none", markeredgecolor=COLORES[2],
                 markeredgewidth=1.2)]
    fig.legend(hv, ["Círculo vacío: menos de 70% de las escuelas\ndel país están en la base"], loc="lower left",
               bbox_to_anchor=(0.02, 0.0), handletextpad=0.3)
    return guardar(fig, "mapa")


TASA_CORTES = [0, 250, 500, 750, 1001]  # por cada 1.000 jóvenes: la misma partición que 25%, 50% y 75%
TASA_ETIQ = ["Menos de 25%", "25% a 50%", "50% a 75%", "75% o más"]
TASA_POB_MIN = 1_000  # hexágonos con menos jóvenes no se pintan: su tasa es poco estable


def _suma_hex(u, col):
    f0, a0 = plt.subplots()
    h = a0.hexbin(u.lon, u.lat, C=u[col], gridsize=HEX_GRID, extent=EXT, reduce_C_function=np.sum, mincnt=1)
    off, val = h.get_offsets(), np.asarray(h.get_array())
    plt.close(f0)
    return off, val


def hexagonos(u, medida="cantidad"):
    """Clase de color por hexágono. cantidad: jóvenes sin acceso; tasa: sin acceso por cada 1.000 jóvenes."""
    off, sin = _suma_hex(u, "sin")
    if medida == "cantidad":
        ok = sin >= 500  # hexágonos casi vacíos no se pintan
        return off[ok], np.digitize(sin[ok], CALOR_CORTES) - 1
    _, pob = _suma_hex(u, "population_base")
    ok = pob >= TASA_POB_MIN
    return off[ok], np.digitize(sin[ok] / pob[ok] * 1000, TASA_CORTES) - 1


def pintar_hex(ax, off, k, borde=0.2):
    """Una capa por clase de color, con su id, para que en el SVG cada clase se pueda editar aparte."""
    for i in range(len(COLORES)):
        m = k == i
        if m.any():
            ax.hexbin(off[m, 0], off[m, 1], C=k[m], gridsize=HEX_GRID, extent=EXT, reduce_C_function=np.max,
                      cmap=matplotlib.colors.ListedColormap(COLORES), vmin=-0.5, vmax=3.5, linewidths=borde,
                      edgecolors="white", zorder=2, gid=f"clase_{i}")


CARIBE_PAISES = ["BHS", "BRB", "DOM", "JAM"]
CARIBE_NOMBRES = [  # (nombre, lon, lat, alineación): el nombre va en el mar, junto a cada país
    ("Bahamas", -74.6, 26.3, "left"), ("Jamaica", -78.6, 16.6, "left"),
    ("Rep.\nDominicana", -69.0, 21.0, "left"), ("Barbados", -60.4, 14.7, "right"),
]
BARBADOS = (-59.55, 13.17)  # círculo de contorno: la isla casi no se ve a esta escala
UNIDAD_POB_MIN = 100  # en el recuadro cada unidad es un municipio o región: mínimo de jóvenes para pintarla


F_CARIBE = RAIZ / "insumos" / "mapa_caribe.geojson"  # polígonos del recuadro, exportados por preparar()


def exportar_caribe(u, isos=CARIBE_PAISES, tol=0.005):
    """Polígonos simplificados de los municipios (o regiones) de `isos`, desde los límites LAC de la plataforma."""
    import json

    import shapefile
    from shapely.geometry import mapping, shape as _shape
    v = u[u.isoalpha3.isin(isos)].set_index("pcode")
    feats = []
    for nivel, campo in [(2, "ADM2_PCODE"), (1, "ADM1_PCODE")]:
        sh = shapefile.Reader(str(LIM / f"level {nivel}" / f"lac-level-{nivel}.shp"), encoding="latin-1")
        i = [f[0] for f in sh.fields[1:]].index(campo)
        for rec, shp in zip(sh.iterRecords(), sh.iterShapes()):
            pc = rec[i]
            if pc not in v.index or (nivel == 1) != (v.loc[pc, "idgeo"] == "admin1"):
                continue
            g = _shape(shp.__geo_interface__).simplify(tol, preserve_topology=True)
            feats.append({"type": "Feature", "properties": {"pcode": pc}, "geometry": mapping(g)})
    F_CARIBE.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")


def poligonos_unidades(u, isos):
    """Polígonos de los municipios (o regiones) de `isos` con su fila de `u`, para pintar el recuadro por unidad."""
    import json

    from shapely.geometry import shape as _shape
    v = u[u.isoalpha3.isin(isos)].set_index("pcode")
    out = []
    for f in json.loads(F_CARIBE.read_text(encoding="utf-8"))["features"]:
        pc = f["properties"]["pcode"]
        if pc not in v.index:
            continue
        g = _shape(f["geometry"])
        for pol in getattr(g, "geoms", [g]):
            if pol.geom_type == "Polygon" and not pol.is_empty:
                out.append((Polygon(np.asarray(pol.exterior.coords), closed=True), v.loc[pc]))
    return out


def clase_unidad(r, medida):
    if medida == "cantidad":
        return np.digitize(r.sin, CALOR_CORTES) - 1 if r.sin >= 500 else None
    if r.population_base < UNIDAD_POB_MIN:
        return None
    return np.digitize(r.sin / r.population_base * 1000, TASA_CORTES) - 1


CARIBE = (-79.5, -58.5, 12.0, 27.5)  # recuadro ampliado: Bahamas, Jamaica, Rep. Dominicana, Barbados
CARIBE_EN = (-121.0, -54.5, 42.5, 31.4)  # dónde va el recuadro, en grados del mapa principal (Pacífico)


MAPA_IMP_IN = 4.6  # impresión: ancho del mapa dentro de la figura de 6,9 in; la leyenda va a la derecha. Con 5,25 el mapa
# ocupaba la mitad del alto de la página, por encima de los mapas de la nota CIMA 29.


def dibujar_calor(u: pd.DataFrame, medida="tasa", v=MOVIL):
    """Teléfono: leyenda debajo del mapa. Impresión: mapa de 4,6 in y leyenda en una columna a la derecha,
    para que la figura no ocupe una página entera. Los hexágonos bajo el recuadro del Caribe no se pintan:
    ese rectángulo solo indica dónde está el recuadro, que muestra cada municipio o región."""
    estilo(v)
    from matplotlib.patches import Circle, Patch, Rectangle
    lado = v is not MOVIL
    if lado:
        alto = MAPA_IMP_IN * (EXT[3] - EXT[2]) / (EXT[1] - EXT[0])
        fig = plt.figure(figsize=(v.ancho, alto))
        ax = fig.add_axes([0, 0, MAPA_IMP_IN / v.ancho, 1])
        x_ley = (MAPA_IMP_IN + 0.05) / v.ancho
    else:
        alto_mapa = v.ancho * (EXT[3] - EXT[2]) / (EXT[1] - EXT[0])
        leyenda = 1.25
        alto = alto_mapa + leyenda
        fig = plt.figure(figsize=(v.ancho, alto))
        ax = fig.add_axes([0, leyenda / alto, 1, alto_mapa / alto])
    den, fue = paises()
    fondo(ax, den, fue)
    off, k = hexagonos(u, medida)
    x0, x1, y0, y1 = CARIBE
    dentro = (off[:, 0] >= x0) & (off[:, 0] <= x1) & (off[:, 1] >= y0) & (off[:, 1] <= y1)
    pintar_hex(ax, off[~dentro], k[~dentro])
    bordes(ax, den)
    ax.set_xlim(*EXT[:2])
    ax.set_ylim(*EXT[2:])
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, edgecolor=TINTA2, linewidth=0.6, zorder=4,
                           gid="marco_recuadro"))
    ins = ax.inset_axes(CARIBE_EN, transform=ax.transData)
    den_i, fue_i = paises(tol=0.005)
    import copy
    ins.add_collection(PatchCollection([copy.copy(q) for q in fue_i], facecolor=FUERA, edgecolor=FUERA_BORDE,
                                       linewidth=0.5, zorder=0))
    ins.add_collection(PatchCollection([copy.copy(q) for q in den_i], facecolor=DENTRO, edgecolor="none", zorder=1))
    pol = [(q, clase_unidad(r, medida)) for q, r in poligonos_unidades(u, CARIBE_PAISES)]
    pol = [(q, c) for q, c in pol if c is not None]
    ins.add_collection(PatchCollection([q for q, _ in pol], facecolor=[COLORES[c] for _, c in pol],
                                       edgecolor="white", linewidth=0.2, zorder=2, gid="recuadro_unidades"))
    bordes(ins, den_i, ancho=0.6)
    for nom, x, y, ha in CARIBE_NOMBRES:
        ins.text(x, y, nom, fontsize=v.letra, ha=ha, va="center", color=TINTA, zorder=5, gid=f"nombre_{nom.replace(chr(10), ' ')}", linespacing=1.0)
    ins.add_patch(Circle(BARBADOS, 0.75, fill=False, edgecolor=TINTA, linewidth=0.8 * v.esc, zorder=5,
                         gid="circulo_barbados"))
    ins.set_xlim(x0, x1)
    ins.set_ylim(y0, y1)
    ins.set_aspect("equal")
    ins.set_xticks([])
    ins.set_yticks([])
    for sp in ins.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor(TINTA2)
        sp.set_linewidth(0.6)
    ins.set_facecolor("white")
    hh = [Line2D([], [], ls="", marker="h", markersize=10 * v.esc, markerfacecolor=c, markeredgecolor="white")
          for c in COLORES]
    hh.append(Patch(facecolor=FUERA, edgecolor=FUERA_BORDE, linewidth=0.6))
    etiq = TASA_ETIQ + ["Fuera del estudio"]
    titulo = "Jóvenes sin acceso"
    if lado:
        fig.legend(hh, etiq, loc="upper left", bbox_to_anchor=(x_ley, 0.98), ncol=1, alignment="left",
                   title=titulo, title_fontsize=v.letra, handletextpad=0.3, labelspacing=0.4)
    else:
        fig.legend(hh, etiq, loc="upper left", bbox_to_anchor=(0.02, leyenda / alto), ncol=2, alignment="left",
                   title=titulo, title_fontsize=v.letra, handletextpad=0.3, columnspacing=1.0, labelspacing=0.3)
    return guardar(fig, "mapa_tasa", v)


def preparar():
    """Desde la plataforma (../accessibility_platform): resultados/mapa_unidades.csv e insumos/mapa_caribe.geojson."""
    u = unidades()
    c2, c1 = centroides(2, "ADM2_PCODE"), centroides(1, "ADM1_PCODE")
    xy = [c2.get(p) if g == "admin2" else c1.get(p) for g, p in zip(u.idgeo, u.pcode)]
    u["lon"] = [np.nan if v is None else v[0] for v in xy]
    u["lat"] = [np.nan if v is None else v[1] for v in xy]
    cob = cobertura().set_index("iso")["pct_universo"]
    u["bajo70"] = u.isoalpha3.map(cob) < 70
    u = u.merge(escuelas_qc(), on="pcode", how="left")
    u["fuera"] = (u.esc_base > 0) & (1 - u.esc_calculo / u.esc_base >= EXCL_MAX)
    cols = ["isoalpha3", "idgeo", "pcode", "value", "population_base", "sin", "lon", "lat", "bajo70",
            "esc_base", "esc_calculo", "fuera"]
    u[cols].round(4).to_csv(RES / "mapa_unidades.csv", index=False)
    exportar_caribe(u)


def main():
    import sys
    if "--preparar" in sys.argv:
        preparar()
    u = pd.read_csv(RES / "mapa_unidades.csv")
    print(f"fuera por control de calidad: {u.fuera.sum()} municipios, {u.sin[u.fuera].sum() / 1e6:.2f} millones "
          f"({u.sin[u.fuera].sum() / u.sin.sum() * 100:.1f} % de los sin acceso)")
    falta = u.lon.isna()
    print(f"unidades {len(u)}; sin geometría {falta.sum()} ({u.sin[falta].sum() / u.sin.sum() * 100:.2f} % de los sin acceso)")
    print(f"sin acceso: {u.sin.sum() / 1e6:.3f} millones")
    v = u[~falta & ~u.fuera]
    # El único mapa de la nota: porcentaje sin acceso por hexágono, versiones de teléfono e impresión.
    # Los mapas de círculos (dibujar) y de cantidad por hexágono ya no se usan (comité, fila 24).
    print(dibujar_calor(v, "tasa", MOVIL))
    print(dibujar_calor(v, "tasa", IMPRESION))


if __name__ == "__main__":
    main()
