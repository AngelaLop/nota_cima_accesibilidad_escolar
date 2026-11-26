"""Genera un gráfico por sección en figuras/.

Regla de color (comité, fila 16): azul para la serie que se rotula, gris para la de comparación;
verde, naranja y rojo solo para los tramos de tiempo a pie. Cada barra, punto y rótulo lleva un id
(set_gid) para que el SVG editable diga qué es cada cosa.

Correr: uv run python scripts/graficos.py
"""
import matplotlib.pyplot as plt

import pandas as pd

from comun import (REGION, VERSIONES, AZUL, GRIS, NARANJA, cobertura, por_pais, GRILLA, NIVEL, PAIS, TINTA, etiqueta,
                   TINTA2, estilo, filtro, guardar, indicadores, no_urbana, no_urbana_pais, regional)


def pct(v):
    return f"{v:.0f}%"


# Tiempo a pie: verde oscuro, naranja, rojo. Con el verde #0a6e47 el blanco tiene contraste 6,3:1; sobre el
# naranja el número va en negro (6,2:1), porque el blanco daba 3,2:1 (comité, fila 18).
TRAMOS = [("le30", "≤30 min", "#0a6e47"), ("30-60", "30-60 min", "#eb6834"), (">60", ">60 min", "#a8262b")]
COLOR_NUMERO = {"le30": "white", "30-60": TINTA, ">60": "white"}


def _nombre(k):
    return REGION if k == "ALC" else etiqueta(k)


def _negrita_region(ax):
    for lab in ax.get_yticklabels():
        if lab.get_text() == REGION:
            lab.set_fontweight("bold")


def fig_s0(d, v):
    """Región: % por tramo de tiempo a pie (≤30, 30-60, >60), por nivel."""
    niveles = ["primaria", "secbaja", "secalta"]
    fig, ax = plt.subplots(figsize=(v.ancho, v.alto(2.7)))
    y = list(range(len(niveles)))[::-1]
    for yi, lv in zip(y, niveles):
        le30, le60 = regional(d, level=lv, band="le30"), regional(d, level=lv, band="le60")
        izq = 0.0
        for (col, et, color), val in zip(TRAMOS, [le30, le60 - le30, 100 - le60]):
            b = ax.barh(yi, val, left=izq, color=color, height=0.6, edgecolor="white", linewidth=1.5 * v.esc,
                        label=et if yi == y[0] else None)
            b[0].set_gid(f"tramo_{col}_{lv}")
            ax.text(izq + val / 2, yi, f"{val:.0f}", va="center", ha="center", color=COLOR_NUMERO[col],
                    fontsize=v.letra, fontweight="bold" if col == "le30" else "normal", gid=f"valor_{col}_{lv}")
            izq += val
    ax.set_yticks(y, [NIVEL[lv] for lv in niveles])
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, ncol=3, loc="upper left", bbox_to_anchor=(0.01, 0.995), handlelength=1.0,
               columnspacing=0.8, handletextpad=0.4)
    v.margenes(fig, left=0.37, right=0.95, top=0.84, bottom=0.12)
    return guardar(fig, "s0_entrada", v)


def bandas_pais(d, level, mode="walking"):
    """Tabla país × tramo exclusivo (≤30, 30-60, >60), más la fila regional."""
    t = filtro(d, mode=mode, band=None, level=level).pivot_table(index="isoalpha3", columns="time_band", values="value")
    t.loc["ALC"] = [regional(d, mode=mode, level=level, band=b) for b in t.columns]
    return pd.DataFrame({"le30": t.le30, "30-60": t.le60 - t.le30, ">60": 100 - t.le60})


def fig_s1(d, v):
    """Barras apiladas por país, a pie: primaria y educación media lado a lado, mismo orden de países.
    Los mismos tres tramos y colores que el gráfico de la entrada (comité, fila 19)."""
    orden = bandas_pais(d, "secalta").drop("ALC").sort_values("le30").index.tolist() + ["ALC"]
    alto = v.alto(7.2, imp=4.3)
    fig, axes = plt.subplots(1, 2, figsize=(v.ancho, alto), sharey=True)
    for ax, lv in zip(axes, ["primaria", "secalta"]):
        t = bandas_pais(d, lv).loc[orden]
        izq = pd.Series(0.0, index=orden)
        for col, et, color in TRAMOS:
            barras = ax.barh(range(len(orden)), t[col], left=izq, color=color, height=0.72, label=et,
                             edgecolor="white", linewidth=0.8 * v.esc)
            for r, k in zip(barras, orden):
                r.set_gid(f"{lv}_{col}_{k}")
            izq += t[col]
        for i, val in enumerate(t["le30"]):
            ax.text(104, i, f"{val:.0f}", va="center", ha="left", fontsize=v.letra, gid=f"{lv}_le30_valor_{orden[i]}",
                    color=TINTA, fontweight="bold" if orden[i] == "ALC" else "normal")
        ax.set_xlim(0, 100)
        # Arriba de la primera barra queda una fila para el encabezado de la columna de valores, debajo del título.
        ax.set_ylim(-0.6, len(orden) + 1.2)
        ax.set_xticks([0, 50, 100], ["0", "50", "100"])
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_bounds(0, 100)
        ax.set_title(NIVEL[lv], loc="left", fontsize=v.letra, fontweight="bold", color=TINTA, pad=2 * v.esc)
        ax.text(104, len(orden) - 0.5, "% ≤30\nmin", fontsize=v.letra, color=TINTA2, ha="left", va="bottom",
                linespacing=1.0, gid=f"{lv}_encabezado")
    axes[0].set_yticks(range(len(orden)), [_nombre(k) for k in orden])
    _negrita_region(axes[0])
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=3, loc="upper left", bbox_to_anchor=(0.01, 0.998), handlelength=1.0,
               columnspacing=0.8, handletextpad=0.4)
    # Separación entre paneles en pulgadas (la del teléfono, a escala), para que no crezca con el ancho.
    izq_m, der_m = 0.36, 0.87
    hueco = 0.62 * ((der_m - izq_m) * 4.5 / 2.42) * v.esc
    k = 4.5 * v.esc / v.ancho
    util = v.ancho * (1 - ((1 - der_m) + izq_m) * k)
    # Encabezado y pie en pulgadas (los del teléfono a escala), para que no se achiquen con el alto.
    v.margenes(fig, left=izq_m, right=der_m, top=1 - 0.72 * v.esc / alto, bottom=0.288 * v.esc / alto,
               wspace=hueco / ((util - hueco) / 2))
    return guardar(fig, "s1_niveles", v)


def _pareados(a, b, et_a, et_b, nombre, alto, v, rotular_b_region=False, alto_imp=None):
    """Puntos pareados por país: a = serie de foco (azul, rotulada), b = comparación (gris).
    La fila regional va arriba y en negrita; con rotular_b_region también lleva el valor de b."""
    orden = a.drop("ALC").sort_values().index.tolist() + ["ALC"]
    alto = v.alto(alto, imp=alto_imp)
    fig, ax = plt.subplots(figsize=(v.ancho, alto))
    y = list(range(len(orden)))
    ax.hlines(y, a[orden], b[orden], color=GRILLA, linewidth=2.5 * v.esc, zorder=1)
    for serie, color, et, cual in [(b, GRIS, et_b, "b"), (a, AZUL, et_a, "a")]:
        for i, k in enumerate(orden):
            ax.scatter([serie[k]], [i], s=58 * v.esc ** 2, color=color, zorder=3, edgecolor="white",
                       linewidth=1.2 * v.esc, label=et if i == 0 else None, gid=f"{cual}_{k}")
    for i, k in enumerate(orden):
        izq = a[k] >= 12  # valores chicos: a la derecha del punto, para no chocar con el nombre del país
        ax.text(a[k] - 3 if izq else a[k] + 3, i, f"{a[k]:.0f}", va="center", ha="right" if izq else "left",
                fontsize=v.letra, color=AZUL if k != "ALC" else TINTA, fontweight="bold" if k == "ALC" else "normal",
                zorder=2, gid=f"valor_a_{k}", bbox=None if izq else dict(facecolor="white", edgecolor="none", pad=0.4))
    if rotular_b_region:
        ax.text(b["ALC"] + 2.5, len(orden) - 1, f"{b['ALC']:.0f}", va="center", ha="left", fontsize=v.letra,
                color=TINTA, fontweight="bold", gid="valor_b_ALC")
    ax.set_yticks(y, [_nombre(k) for k in orden])
    _negrita_region(ax)
    ax.set_xlim(0, 106)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=GRILLA, linewidth=0.8 * v.esc)
    ax.set_axisbelow(True)
    h, l = ax.get_legend_handles_labels()
    fig.legend(h[::-1], l[::-1], ncol=2, loc="upper left", bbox_to_anchor=(0.01, 0.998), handletextpad=0.3,
               columnspacing=1.0)
    v.margenes(fig, left=0.36, right=0.95, top=1 - 0.44 * v.esc / alto, bottom=0.35 * v.esc / alto)
    return guardar(fig, nombre, v)


def fig_s2(d, v):
    """Educación media, ≤30 min: a pie (foco) y en vehículo motorizado (comparación); se rotula el 97% regional."""
    pie = por_pais(d, level="secalta")
    mot = por_pais(d, mode="motorized", level="secalta")
    pie["ALC"] = regional(d, level="secalta")
    mot["ALC"] = regional(d, mode="motorized", level="secalta")
    return _pareados(pie, mot, "A pie", "En vehículo", "s2_transporte", 7.4, v, rotular_b_region=True, alto_imp=4.0)


def fig_s3(d, v):
    """Educación media, a pie ≤30: no urbana (foco) contra urbana por país."""
    urb = por_pais(d, level="secalta", area="urban")
    nou = no_urbana_pais(d, level="secalta")
    urb["ALC"], nou["ALC"] = regional(d, level="secalta", area="urban"), no_urbana(d, level="secalta")
    return _pareados(nou, urb, "Zona no urbana", "Zona urbana", "s3_zona", 7.4, v, alto_imp=4.0)


def fig_s4(d, v):
    """Barras: % del universo escolar oficial que entra al ruteo, por país (lo usa la ficha técnica)."""
    u = cobertura().set_index("iso")["pct_universo"].sort_values()
    fig, ax = plt.subplots(figsize=(v.ancho, v.alto(7.0)))
    colores = [AZUL if val < 70 else GRIS for val in u]
    barras = ax.barh(range(len(u)), u, color=colores, height=0.68)
    for r, k in zip(barras, u.index):
        r.set_gid(f"cobertura_{k}")
    for i, val in enumerate(u):
        ax.text(val + 1.5, i, f"{val:.0f}", va="center", ha="left", fontsize=v.letra, color=TINTA, zorder=4,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    ax.axvline(70, ymax=0.955, color=TINTA2, linewidth=v.esc, linestyle=(0, (3, 2)), zorder=3)
    ax.text(70, len(u) + 0.05, "70%", ha="center", va="bottom", fontsize=v.letra, color=TINTA2)
    ax.set_yticks(range(len(u)), [PAIS[k] for k in u.index])
    ax.set_xlim(0, 108)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=GRILLA, linewidth=0.8 * v.esc)
    ax.set_axisbelow(True)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=AZUL, label="Menos de 70%"), Patch(color=GRIS, label="70% o más")],
               ncol=2, loc="upper left", bbox_to_anchor=(0.02, 0.995), handlelength=1.0, columnspacing=1.0)
    v.margenes(fig, left=0.36, right=0.96, top=0.92, bottom=0.05)
    return guardar(fig, "s4_cobertura", v)


AJUSTE = {  # desplazamiento de etiquetas (puntos) para evitar choques
    "CHL": (-31, 3), "BRA": (6, -3), "BOL": (-10, 7), "COL": (-35, 3), "URY": (6, -1), "PRY": (-35, -10),
    "ARG": (-12, -17), "PER": (6, -4), "ECU": (6, -3), "DOM": (-33, -4), "MEX": (6, -5),
    "CRI": (-31, 2), "SLV": (6, 2), "BHS": (6, -6), "BLZ": (6, -3), "GUY": (6, -3), "JAM": (6, 0),
    "PAN": (6, -3), "BRB": (6, -3), "SUR": (6, -3), "GTM": (6, 0), "HND": (6, -10),
}


def fig_s5(d, v):
    """Dispersión: acceso urbano contra acceso en zona no urbana, educación media, a pie ≤30."""
    urb = por_pais(d, level="secalta", area="urban")
    dis = no_urbana_pais(d, level="secalta")
    fig, ax = plt.subplots(figsize=(v.ancho, v.alto(5.8 if v.nombre == "movil" else 4.9)))
    ax.axhspan(80, 100, color="#eef4fb", zorder=0, gid="franja_80_o_mas")
    ax.axhspan(30, 55, color="#efeeeb", zorder=0, gid="franja_menos_55")
    for k in urb.index:
        ax.scatter([dis[k]], [urb[k]], s=60 * v.esc ** 2, color=AZUL, edgecolor="white", linewidth=1.2 * v.esc,
                   zorder=3, gid=f"punto_{k}")
        dx, dy = AJUSTE.get(k, (5, 2))
        ax.annotate(etiqueta(k, nombre=False), (dis[k], urb[k]), xytext=(dx * v.esc, dy * v.esc), textcoords="offset points",
                    fontsize=v.letra, color=TINTA, gid=f"rotulo_{k}")
    ax.set_xlim(0, 60)
    ax.set_ylim(30, 100)
    ax.set_xticks([0, 20, 40, 60], ["0", "20", "40", "60%"])
    ax.set_yticks([30, 40, 50, 60, 70, 80, 90, 100], ["30", "40", "50", "60", "70", "80", "90", "100%"])
    ax.tick_params(axis="y", colors=TINTA2)
    ax.set_xlabel("Zona no urbana", fontsize=v.letra, color=TINTA2)
    ax.set_ylabel("Zona urbana", fontsize=v.letra, color=TINTA2)
    ax.grid(color=GRILLA, linewidth=0.8 * v.esc)
    ax.set_axisbelow(True)
    v.margenes(fig, left=0.2, right=0.92, top=0.96, bottom=0.1)
    return guardar(fig, "s5_tipos", v)


FIGURAS = [fig_s0, fig_s1, fig_s2, fig_s3, fig_s4, fig_s5]


def main():
    d = indicadores()
    for v in VERSIONES:
        estilo(v)
        for f in FIGURAS:
            print(f(d, v))


if __name__ == "__main__":
    main()
