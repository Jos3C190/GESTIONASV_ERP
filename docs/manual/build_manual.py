"""Arma el manual de Ventas y Compras en Word a partir de contenido.md y las capturas de img/.

Uso (desde la raíz del repositorio):
    python docs/manual/build_manual.py
    powershell -File docs/manual/exportar_pdf.ps1   # actualiza el índice y exporta el PDF con Word

Formato de contenido.md (un bloque por línea o grupo de líneas):
    # Capítulo            -> título 1 (empieza en página nueva)
    ## Sección / ### Sub  -> títulos 2 y 3
    1. Paso               -> lista numerada (la numeración reinicia en cada lista)
    - Viñeta              -> lista con viñetas
    | a | b |             -> tabla (la primera fila es el encabezado; se ignora la fila |---|)
    > Consejo: texto      -> recuadro (Consejo, Importante, Ejemplo, Recuerda)
    ![Pie de foto](img/archivo.png)          -> imagen a todo el ancho
    ![Pie de foto](img/archivo.png){movil}   -> imagen angosta (captura de teléfono)
    **negrita** dentro del texto
    ---                   -> salto de página
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "contenido.md"
OUTPUT = HERE / "Manual-Ventas-y-Compras-GestionaSV.docx"

FONT = "Calibri"
INK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x55, 0x60, 0x6E)
BRAND = RGBColor(0x0B, 0x5C, 0xD5)
CALLOUTS = {
    "Consejo": ("E8F1FD", "0B5CD5"),
    "Recuerda": ("E8F1FD", "0B5CD5"),
    "Importante": ("FDF3E2", "C27803"),
    "Ejemplo": ("EAF6EF", "1F8A4C"),
}


def shade(cell_or_par, fill: str) -> None:
    props = cell_or_par._tc.get_or_add_tcPr() if hasattr(cell_or_par, "_tc") else cell_or_par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    props.append(shd)


def border_left(paragraph, color: str) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    for side, size in (("left", "24"), ("top", "0"), ("bottom", "0"), ("right", "0")):
        if size == "0":
            continue
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "8")
        el.set(qn("w:color"), color)
        borders.append(el)
    ppr.append(borders)


def bottom_rule(paragraph, color: str = "D0D5DD") -> None:
    ppr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    el = OxmlElement("w:bottom")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), "6")
    el.set(qn("w:space"), "4")
    el.set(qn("w:color"), color)
    borders.append(el)
    ppr.append(borders)


def field(paragraph, code: str) -> None:
    """Inserta un campo de Word (PAGE, TOC…); Word lo calcula al abrir o al exportar."""
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = code
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Actualiza el índice: clic derecho → Actualizar campo." if "TOC" in code else "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr, sep, placeholder, end):
        run._r.append(el)


def add_text(paragraph, text: str, size: float | None = None, color: RGBColor | None = None) -> None:
    """Agrega texto con **negritas**."""
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        run = paragraph.add_run(part)
        run.bold = i % 2 == 1
        if size:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color


def setup_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11)
    normal.font.color.rgb = INK
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.12
    for level, size, before, after in ((1, 22, 0, 10), (2, 15, 16, 6), (3, 12.5, 12, 4)):
        style = doc.styles[f"Heading {level}"]
        style.font.name = FONT
        rfonts = style.element.rPr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            style.element.rPr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(attr), FONT)
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rfonts.get(qn(attr)) is not None:
                del rfonts.attrib[qn(attr)]
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BRAND if level == 1 else INK
        pf = style.paragraph_format
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        pf.keep_with_next = True
    for name in ("List Number", "List Bullet"):
        doc.styles[name].font.name = FONT
        doc.styles[name].paragraph_format.space_after = Pt(3)


def cover(doc: Document) -> None:
    for _ in range(5):
        doc.add_paragraph()
    p = doc.add_paragraph()
    add_text(p, "GestionaSV · Grupo Lorena", 13, BRAND)
    p = doc.add_paragraph()
    run = p.add_run("Manual de Compras, Traslados y Ventas")
    run.bold = True
    run.font.size = Pt(32)
    p.paragraph_format.space_after = Pt(12)
    p = doc.add_paragraph()
    add_text(
        p,
        "Guía paso a paso, con pantallas reales, para aprender y presentar el sistema: de la solicitud "
        "de compra al cobro del cliente, pasando por el abastecimiento de las sucursales y la caja.",
        13,
        MUTED,
    )
    bottom_rule(p)
    for _ in range(10):
        doc.add_paragraph()
    for line in (
        "Empresa de demostración: Grupo Lorena, S.A. de C.V. (panadería y pastelería, El Salvador)",
        "Versión del sistema: rama develop, diciembre de 2026",
        "Fecha del manual: 02/12/2026",
    ):
        p = doc.add_paragraph()
        add_text(p, line, 10.5, MUTED)
        p.paragraph_format.space_after = Pt(2)


def toc(doc: Document) -> None:
    doc.add_page_break()
    p = doc.add_paragraph()
    run = p.add_run("Contenido")
    run.bold = True
    run.font.size = Pt(22)
    run.font.color.rgb = BRAND
    field(doc.add_paragraph(), r'TOC \o "1-2" \h \z \u')


def header_footer(section) -> None:
    section.different_first_page_header_footer = True
    hp = section.header.paragraphs[0]
    add_text(hp, "Manual de Compras, Traslados y Ventas · GestionaSV", 9, MUTED)
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_text(fp, "Página ", 9, MUTED)
    field(fp, "PAGE")


def image(doc: Document, path: str, caption: str, narrow: bool, number: int) -> None:
    file = HERE / path
    if not file.exists():
        raise SystemExit(f"Falta la imagen {file}")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(str(file), width=Inches(2.7) if narrow else Inches(6.5))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(12)
    add_text(c, f"Figura {number}. ", 9.5, MUTED)
    c.runs[-1].bold = True
    add_text(c, caption, 9.5, MUTED)


def table(doc: Document, rows: list[list[str]]) -> None:
    cols = len(rows[0])
    t = doc.add_table(rows=len(rows), cols=cols)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r, row in enumerate(rows):
        for c in range(cols):
            cell = t.cell(r, c)
            cell.paragraphs[0].paragraph_format.space_after = Pt(0)
            # mantiene la tabla en una sola página cuando cabe
            cell.paragraphs[0].paragraph_format.keep_with_next = r < len(rows) - 1
            text = row[c] if c < len(row) else ""
            add_text(cell.paragraphs[0], text, 9.5, None)
            if r == 0:
                for run in cell.paragraphs[0].runs:
                    run.bold = True
                shade(cell, "EEF2F7")
    # bordes suaves
    tbl_pr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), "D0D5DD")
        borders.append(el)
    tbl_pr.append(borders)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def callout(doc: Document, kind: str, text: str) -> None:
    fill, line = CALLOUTS.get(kind, CALLOUTS["Consejo"])
    p = doc.add_paragraph()
    shade(p, fill)
    border_left(p, line)
    p.paragraph_format.left_indent = Cm(0.3)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run(f"{kind}. ")
    run.bold = True
    run.font.color.rgb = RGBColor.from_string(line)
    add_text(p, text)


def numbered(doc: Document, text: str, restart: bool, list_id: list[int]) -> None:
    p = doc.add_paragraph(style="List Number")
    add_text(p, text)
    if restart:
        list_id[0] = new_numbering(doc)
    num_pr = p._p.get_or_add_pPr().get_or_add_numPr()
    num_pr.get_or_add_ilvl().val = 0
    num_pr.get_or_add_numId().val = list_id[0]


def new_numbering(doc: Document) -> int:
    """Crea una numeración nueva basada en la de «List Number» para que cada lista empiece en 1."""
    numbering = doc.part.numbering_part.numbering_definitions._numbering
    style = doc.styles["List Number"]
    base_num_id = style.element.pPr.numPr.numId.val
    abstract_id = None
    for num in numbering.findall(qn("w:num")):
        if num.get(qn("w:numId")) == str(base_num_id):
            abstract_id = num.find(qn("w:abstractNumId")).get(qn("w:val"))
    num = numbering.add_num(int(abstract_id))
    override = OxmlElement("w:lvlOverride")
    override.set(qn("w:ilvl"), "0")
    start = OxmlElement("w:startOverride")
    start.set(qn("w:val"), "1")
    override.append(start)
    num.append(override)
    return num.numId


def build() -> None:
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin"):
        setattr(section, side, Inches(1))
    section.top_margin = section.bottom_margin = Inches(0.9)
    setup_styles(doc)
    cover(doc)
    toc(doc)
    header_footer(section)

    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    figure = 0
    list_id = [0]
    previous = ""
    paragraph_buffer: list[str] = []
    table_rows: list[list[str]] = []

    def flush_paragraph() -> None:
        if paragraph_buffer:
            add_text(doc.add_paragraph(), " ".join(paragraph_buffer))
            paragraph_buffer.clear()

    def flush_table() -> None:
        if table_rows:
            table(doc, table_rows)
            table_rows.clear()

    for raw in lines:
        line = raw.rstrip()
        kind = "blank"
        if line.startswith("|"):
            kind = "table"
        elif re.match(r"^\d+\. ", line):
            kind = "number"
        elif line.startswith("- "):
            kind = "bullet"
        elif line.strip():
            kind = "text"
        if kind != "table":
            flush_table()
        if kind != "text" or line.startswith(("#", ">", "!", "---")):
            flush_paragraph()

        if kind == "blank":
            previous = "blank"
            continue
        if line.startswith("# "):
            # salto antes del título (no un párrafo de salto) para no dejar páginas en blanco
            doc.add_heading(line[2:], level=1).paragraph_format.page_break_before = True
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line == "---":
            doc.add_page_break()
        elif line.startswith("> "):
            m = re.match(r"> (\w+): (.*)", line)
            callout(doc, m.group(1), m.group(2)) if m else callout(doc, "Consejo", line[2:])
        elif line.startswith("!["):
            m = re.match(r"!\[(.*)\]\((.*?)\)(\{movil\})?", line)
            figure += 1
            image(doc, m.group(2), m.group(1), bool(m.group(3)), figure)
        elif kind == "table":
            if re.match(r"^\|[\s\-:|]+\|$", line):
                continue
            table_rows.append([c.strip() for c in line.strip("|").split("|")])
        elif kind == "number":
            # Una lista sigue su numeración aunque la corte una imagen: solo «1.» empieza otra.
            restart = line.startswith("1. ") or list_id[0] == 0
            numbered(doc, re.sub(r"^\d+\. ", "", line), restart, list_id)
        elif kind == "bullet":
            add_text(doc.add_paragraph(style="List Bullet"), line[2:])
        else:
            paragraph_buffer.append(line.strip())
        previous = kind
    flush_paragraph()
    flush_table()
    doc.core_properties.title = "Manual de Compras, Traslados y Ventas"
    doc.core_properties.author = "GestionaSV"
    doc.save(OUTPUT)
    print(f"{OUTPUT.name}: {figure} figuras")


if __name__ == "__main__":
    build()
