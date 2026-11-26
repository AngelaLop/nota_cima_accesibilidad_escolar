# ¿Qué tan lejos queda la escuela?

Nota CIMA (BID) sobre el acceso a pie y en vehículo a la escuela pública en 22 países de América Latina y el Caribe. Este repositorio tiene lo necesario para reproducir la nota: el texto, los gráficos y el mapa.

## Requisitos

- [uv](https://docs.astral.sh/uv/), que instala Python 3.13 y las dependencias.
- [Quarto](https://quarto.org/) (probado con la versión 1.10.18). Trae pandoc, que genera el Word.

## Reproducir la nota

```
uv sync
uv run python scripts/graficos.py
uv run python scripts/mapa.py
quarto render nota.qmd --to docx
```

El último paso genera `nota.docx` con el texto y los cinco gráficos.

Para la versión web y el PDF (tamaño carta, necesita Google Chrome instalado):

```
quarto render nota.qmd --to html
uv sync --group pdf
uv run python scripts/pdf_nota.py
```

`nota.pdf` también está en el repositorio, ya generado, para leerlo sin correr nada.

Los scripts escriben en `figuras/`:

- `figuras/*.png`: versión para el teléfono.
- `figuras/impresion/*.png`: versión para PDF, pantalla ancha y Word.
- `figuras/editables/`: los mismos gráficos en SVG con el texto editable, para diseño.

Dos corridas dan archivos idénticos.

## Contenido

- `nota.qmd`: texto de la nota. `nota.css`: estilo de la versión web. `solo_impresion.lua`: deja en el Word solo la versión de impresión de cada gráfico.
- `scripts/comun.py`: lectura de los datos, agregación regional y estilo de los gráficos.
- `scripts/graficos.py`: gráficos de barras y de puntos.
- `scripts/pdf_nota.py`: imprime `nota.html` a `nota.pdf` como lo hace Chrome con "Guardar como PDF".
- `scripts/mapa.py`: mapa por hexágonos de los jóvenes de 15 a 19 años sin una escuela pública de educación media a 30 minutos a pie.
- `resultados/`: indicadores ya calculados, que leen los scripts.
  - `indicadores_pais.csv`: acceso por país, nivel, modo, sector, zona, quintil y tramo de tiempo.
  - `brechas_pais.csv`: brechas entre grupos por país.
  - `cobertura_escuelas.csv`: parte de las escuelas de cada país que entró al cálculo.
  - `mapa_unidades.csv`: acceso por municipio (o región en Bahamas, Belice, Barbados, Jamaica y Uruguay), con su ubicación.
- `insumos/`: límites de países de Natural Earth 1:50m y polígonos de los municipios del recuadro del Caribe.
- `fuentes/`: tipografía Montserrat.

## De dónde salen los datos

Los archivos de `resultados/` son extractos de la plataforma de accesibilidad escolar de CIMA/BID, que calcula tiempos de viaje por la red vial de OpenStreetMap (OSRM) y población de WorldPop. La plataforma no es pública. Quien tenga acceso puede regenerar los insumos del mapa con `uv sync --group plataforma` y `uv run python scripts/mapa.py --preparar`, con la plataforma clonada en `../accessibility_platform`.

## Licencias

- Código (`scripts/`, `solo_impresion.lua`): MIT, ver `LICENSE`.
- Texto de la nota, gráficos y `nota.pdf`: CC BY 4.0, ver `LICENSE-contenido`.
- Montserrat: SIL Open Font License, ver `fuentes/OFL.txt`.
- Natural Earth: dominio público.
