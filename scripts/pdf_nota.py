"""Imprime nota.html a PDF como lo hace Chrome con "Guardar como PDF": carta, márgenes de 0,4 in.

Uso: uv run python scripts/pdf_nota.py   (requiere quarto render antes; escribe nota.pdf, fuera de git)
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]


def main(html=RAIZ / "nota.html", pdf=RAIZ / "nota.pdf"):
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page()
        pg.goto(html.as_uri())
        pg.emulate_media(media="print")
        # Número de página al pie, dentro del margen inferior, como en las notas CIMA.
        pie = ('<div style="width:100%;font-size:7pt;color:#52514e;text-align:right;padding-right:0.4in;'
               'font-family:sans-serif"><span class="pageNumber"></span></div>')
        pg.pdf(path=str(pdf), format="Letter", print_background=True, display_header_footer=True,
               header_template="<div></div>", footer_template=pie,
               margin={"top": "0.4in", "bottom": "0.4in", "left": "0.4in", "right": "0.4in"})
        b.close()
    print(pdf)


if __name__ == "__main__":
    main()
