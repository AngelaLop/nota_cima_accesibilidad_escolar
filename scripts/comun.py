"""Lectura de los extractos, agregación regional y estilo de gráficos.

Agregación regional: promedio de `value` ponderado por `population_base` entre
las filas de nivel país. Es el mismo método que usa la plataforma para agregar
entre niveles (accessibility_platform/pipeline/export_dashboard_data.py,
función _weighted_regime_pct).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
RES = RAIZ / "resultados"
FIG = RAIZ / "figuras"

F_IND = "../accessibility_platform/results/accessibility/indicadores_accesibilidad_osrm.csv"
F_BRE = "../accessibility_platform/results/accessibility/brechas_acceso_osrm.csv"
F_QC = "../accessibility_platform/results/QC/accessibility/qc_accessibility_checks.csv"
F_COV = "../accessibility_platform/results/school_coverage_assessment.csv"

PAIS = {
    "ARG": "Argentina", "BHS": "Bahamas", "BLZ": "Belice", "BOL": "Bolivia",
    "BRA": "Brasil", "BRB": "Barbados", "CHL": "Chile", "COL": "Colombia",
    "CRI": "Costa Rica", "DOM": "Rep. Dominicana", "ECU": "Ecuador",
    "GTM": "Guatemala", "GUY": "Guyana", "HND": "Honduras", "JAM": "Jamaica",
    "MEX": "México", "PAN": "Panamá", "PER": "Perú", "PRY": "Paraguay",
    "SLV": "El Salvador", "SUR": "Surinam", "URY": "Uruguay",
}
# Marca de país en gráficos y texto. Guatemala: la mayor parte de la matrícula de educación
# media es privada (UIS) y la base no tiene escuelas privadas; además, ninguna escuela pública
# de educación media de la capital entró al cálculo (resultados/mapa_unidades.csv, GT0101).
MARCA = {"GTM": "*"}


def etiqueta(iso: str, nombre: bool = True) -> str:
    return (PAIS[iso] if nombre else iso) + MARCA.get(iso, "")


NIVEL = {"primaria": "Primaria", "secbaja": "Secundaria básica", "secalta": "Educación media"}

# Paleta validada con dataviz/scripts/validate_palette.js (modo claro).
AZUL, AQUA, NARANJA = "#2a78d6", "#1baf7a", "#eb6834"
# Regla de color de la nota (comité, fila 16): azul para la serie que se rotula, gris para la de comparación;
# verde, naranja y rojo solo para los tramos de tiempo a pie.
GRIS = "#9a9893"
TINTA, TINTA2, GRILLA = "#0b0b0b", "#52514e", "#e4e2dc"
REGION = "Región (22 países)"

# Legibilidad en iPhone: ancho fijo y tamaño mínimo de letra (ver tests).
ANCHO_IN = 4.5
LETRA_MIN_PT = 11

# Versión para PDF y pantalla ancha, con las proporciones de las notas CIMA 33, 37 y 38
# (resultados/medidas_pdf.md): gráficos de 76% a 92% del ancho de página carta, rótulos de 7 a 10 pt.
ANCHO_IMP_IN = 6.9
LETRA_IMP_PT = 8


class Version:
    """Ancho y letra de una versión del gráfico. `esc` lleva a escala lo que se diseñó para el teléfono
    (alturas, márgenes en pulgadas, tamaños de punto) para que la proporción con la letra se mantenga."""

    def __init__(self, nombre, ancho, letra, dpi):
        self.nombre, self.ancho, self.letra, self.dpi = nombre, ancho, letra, dpi
        self.esc = letra / LETRA_MIN_PT
        self.carpeta = "" if nombre == "movil" else nombre

    def alto(self, alto_movil, imp=None):
        """Alto en pulgadas. `imp` fija el alto de la versión de impresión cuando el del teléfono a escala la deja
        más alta que los gráficos de las notas CIMA (resultados/medidas_pdf.md)."""
        if imp is not None and self.nombre == "impresion":
            return imp
        return alto_movil * self.esc

    def margenes(self, fig, left, right, top, bottom, **kw):
        """Márgenes dados como fracción del lienzo del teléfono (4,5 in): se pasan a pulgadas y se llevan a escala."""
        k = ANCHO_IN * self.esc / self.ancho
        fig.subplots_adjust(left=left * k, right=1 - (1 - right) * k, top=top, bottom=bottom, **kw)


# Resolución: el teléfono muestra la figura de 4,5 in a 339 px CSS; a 240 dpi son 1.080 px, 3,2 por px CSS
# (el iPhone usa 3). Impresión a 300 dpi.
MOVIL = Version("movil", ANCHO_IN, LETRA_MIN_PT, 240)
IMPRESION = Version("impresion", ANCHO_IMP_IN, LETRA_IMP_PT, 300)
VERSIONES = [MOVIL, IMPRESION]


def indicadores() -> pd.DataFrame:
    d = pd.read_csv(RES / "indicadores_pais.csv")
    return d[d["indicator"] == "accesibilidad_geografica"]


def brechas() -> pd.DataFrame:
    return pd.read_csv(RES / "brechas_pais.csv")


def cobertura() -> pd.DataFrame:
    return pd.read_csv(RES / "cobertura_escuelas.csv")


def filtro(d, mode="walking", band="le30", level=None, sector="Public", area="Total", quintile="Total"):
    m = (d["mode"] == mode) & (d["sector"] == sector) & (d["area"] == area) & (d["quintile"] == quintile)
    if band is not None:
        m &= d["time_band"] == band
    if level is not None:
        m &= d["education_level"] == level
    return d[m]


def regional(d, **kw) -> float:
    s = filtro(d, **kw)
    return float((s["value"] * s["population_base"]).sum() / s["population_base"].sum())


def poblacion(d, **kw) -> float:
    return float(filtro(d, **kw)["population_base"].sum())


def por_pais(d, **kw) -> pd.Series:
    return filtro(d, **kw).set_index("isoalpha3")["value"]


NO_URBANA = ["semiurban", "rural"]  # no urbana = semiurbana + dispersa; con urbana suman la fila Total


def no_urbana_pais(d, **kw) -> pd.Series:
    """Acceso en zona no urbana por país: promedio de semiurbana y dispersa ponderado por population_base."""
    s = pd.concat([filtro(d, area=a, **kw) for a in NO_URBANA])
    s = s.assign(vp=s["value"] * s["population_base"]).groupby("isoalpha3")[["vp", "population_base"]].sum()
    return s["vp"] / s["population_base"]


def no_urbana(d, **kw) -> float:
    """Acceso regional en zona no urbana (22 países), ponderado por population_base."""
    s = pd.concat([filtro(d, area=a, **kw) for a in NO_URBANA])
    return float((s["value"] * s["population_base"]).sum() / s["population_base"].sum())


# ---------------------------------------------------------------- gráficos

FUENTES = RAIZ / "fuentes"  # Montserrat, licencia SIL Open Font License 1.1 (fuentes/OFL.txt): la letra de las notas CIMA


def registrar_montserrat():
    from matplotlib import font_manager
    for ttf in sorted(FUENTES.glob("Montserrat-*.ttf")):
        font_manager.fontManager.addfont(str(ttf))


def estilo(v=MOVIL):
    registrar_montserrat()
    plt.rcParams.update({
        "font.family": "Montserrat",
        "font.size": v.letra,
        "svg.fonttype": "none",  # texto como texto en el SVG, editable en Illustrator
        "svg.hashsalt": "nota-cima",  # ids fijos: dos corridas dan el mismo SVG
        "axes.edgecolor": GRILLA,
        "axes.labelcolor": TINTA2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": TINTA2,
        "ytick.color": TINTA,
        "xtick.labelsize": v.letra,
        "ytick.labelsize": v.letra,
        "legend.fontsize": v.letra,
        "axes.linewidth": 0.8 * v.esc,
        "xtick.major.width": 0.8 * v.esc,
        "xtick.major.size": 3.5 * v.esc,
        "ytick.major.size": 3.5 * v.esc,
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.dpi": v.dpi,
    })


def guardar(fig, nombre: str, v=MOVIL) -> Path:
    """Guarda el PNG para la nota y el SVG editable para diseño; registra ancho y letra más chica.

    Versión del teléfono en figuras/ y figuras/editables/; versión de impresión en figuras/impresion/
    y figuras/editables/impresion/. En medidas.json la clave lleva la carpeta (impresion/s0_entrada)."""
    import json
    import statistics

    png_dir, svg_dir = FIG / v.carpeta, FIG / "editables" / v.carpeta
    png_dir.mkdir(parents=True, exist_ok=True)
    svg_dir.mkdir(parents=True, exist_ok=True)
    fig.canvas.draw()
    tamanos = [t.get_fontsize() for t in fig.findobj(matplotlib.text.Text) if t.get_text().strip() and t.get_visible()]
    ruta = png_dir / f"{nombre}.png"
    fig.savefig(ruta, bbox_inches=None)
    fig.savefig(svg_dir / f"{nombre}.svg", bbox_inches=None, metadata={"Date": None})
    plt.close(fig)
    reg_path = FIG / "medidas.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {}
    clave = f"{v.carpeta}/{nombre}" if v.carpeta else nombre
    reg[clave] = {"ancho_in": fig.get_figwidth(), "letra_min_pt": min(tamanos),
                  "letra_mediana_pt": statistics.median(tamanos), "version": v.nombre}
    reg_path.write_text(json.dumps(reg, indent=2, sort_keys=True), encoding="utf-8")
    return ruta
