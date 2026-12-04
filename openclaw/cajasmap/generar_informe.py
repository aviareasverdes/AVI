# -*- coding: utf-8 -*-
"""CAJAS MAP: arma el informe Word (editable) de una visita en terreno.

Uso:  python3 generar_informe.py <carpeta_fotos> <carpeta_trabajo> <salida.docx>

- Lee sellos.csv (fecha, hora, GPS y dirección leídos del sello de cada foto).
- Estados y observaciones: diccionario ESTADOS (propuesta, se edita en el Word).
- Mapas: teselas de OpenStreetMap (© colaboradores de OpenStreetMap).
"""
import csv
import io
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

AQUI = Path(__file__).parent
FOTOS = Path(sys.argv[1])
TRAB = Path(sys.argv[2]); TRAB.mkdir(parents=True, exist_ok=True)
SALIDA = Path(sys.argv[3])
CACHE = TRAB / "teselas"; CACHE.mkdir(exist_ok=True)
MINI = TRAB / "mini"; MINI.mkdir(exist_ok=True)
FOTOS_W = TRAB / "fotos_web"; FOTOS_W.mkdir(exist_ok=True)

# ---------------------------------------------------------------- estados
COLORES = {
    "Caja cerrada": "#1b7f3b",
    "Caja abierta": "#e67e22",
    "Medidor visible": "#1f5fbf",
    "Caja sin tapa": "#7d3c98",
    "Enterrada": "#c0392b",
}
CC, CA, MV, ST, EN = "Caja cerrada", "Caja abierta", "Medidor visible", "Caja sin tapa", "Enterrada"
ESTADOS = {
    69: (CC, "Tapa verde con candado, en el pasto."),
    70: (CC, "Tapa pequeña junto a la vereda, en el pasto. Vereda mojada junto a la caja."),
    71: (CC, "Tapa verde en vereda de cemento, junto a una palmera."),
    72: (CA, "Tapa oxidada levantada. Basura dentro; medidor no visible."),
    73: (CA, "Tapa verde levantada, en jardín con corteza roja. Objeto circular y basura dentro."),
    74: (CC, "Tapa verde en jardín con corteza roja."),
    75: (CA, "Tapa levantada. Hay un trapo dentro. Suelo de grava."),
    76: (CC, "Tapa metálica gris, en suelo de grava, junto a una palmera."),
    77: (CC, "Tapa verde claro, en el pasto del bandejón."),
    78: (CC, "Tapa oxidada, en el pasto, junto a una banca."),
    79: (CC, "Tapa verde en vereda de cemento."),
    80: (CA, "Tapa verde abierta. Botellas y basura dentro."),
    81: (CC, "Tapa verde con marco de cemento, en el pasto."),
    82: (CC, "Tapa oxidada con candado, en el pasto."),
    83: (CC, "Tapa verde en vereda, junto a una jardinera."),
    84: (CA, "Tapa verde abierta. Ramas y restos dentro."),
    85: (CA, "Tapa verde torcida, apoyada sobre la caja. Suelo de grava."),
    86: (CA, "Tapa levantada. Cables dentro; medidor no visible."),
    87: (MV, "Caja abierta con cables. Medidor al fondo."),
    88: (MV, "Misma caja de la foto anterior. Medidor al fondo, entre cables."),
    89: (MV, "Primer plano del medidor, rodeado de cables y escombros."),
    90: (CC, "Tapa verde desalineada, con una rama de palma encima. Suelo de grava."),
    91: (CC, "Tapa verde desplazada, no cierra bien. Suelo de grava."),
    92: (CA, "Tapa levantada. Cables y basura dentro."),
    93: (CC, "Tapa verde apenas visible bajo la sombra de una reja. Suelo de grava."),
    94: (MV, "Caja abierta en el pasto, con la tapa oxidada levantada. Manguera conectada y medidor con agua al fondo."),
    95: (MV, "Medidor con agua acumulada. Serie legible: R18AA0100209 (por confirmar)."),
    96: (CC, "Tapa verde en suelo de grava, junto a una reja. Al fondo se ve otra tapa redonda."),
    97: (CA, "Tapa levantada. Basura dentro."),
    98: (CA, "Tapa verde abierta. Basura y cables dentro. Tierra alrededor."),
    99: (CC, "Tapa verde-gris torcida, en suelo de tierra, junto a una reja."),
    100: (CC, "Tapa verde en suelo de arena, con maleza alrededor."),
    101: (CA, "Tapa abierta. Cartones y basura dentro."),
    102: (EN, "Marco de cemento lleno de tierra y pasto seco. Sin tapa ni medidor visible."),
    103: (MV, "Caja abierta con medidor. Lata y basura dentro."),
    104: (MV, "Primer plano del medidor (tapa blanca), con basura alrededor."),
    107: (ST, "Caja sin tapa, en el pasto. Se ven una manguera y un cable; medidor difícil de ver."),
    108: (MV, "Medidor con la tapa abierta, entre tierra y hojas."),
    109: (MV, "Medidor con la tapa cerrada (código de barras visible), entre tierra y hojas."),
    110: (MV, "Marco de cemento con el medidor al fondo, tierra y basura."),
    111: (MV, "Primer plano del medidor entre hojas y bolsas plásticas."),
    112: (ST, "Marco de cemento sin tapa. Papeles y basura dentro; medidor no visible."),
    113: (ST, "Marco de cemento sin tapa. Restos dentro; medidor no visible."),
    114: (EN, "Marco de cemento en forma de U, cubierto de arena. Sin medidor visible."),
    115: (EN, "Solo arena. Se ve un rectángulo marcado con pintura blanca donde estaría la caja."),
    116: (EN, "Marco de cemento cubierto de tierra y pasto, al pie de un árbol. Sin medidor visible."),
    117: (ST, "Marco de cemento sin tapa. Tierra y basura dentro; medidor no visible."),
    118: (EN, "Marco de cemento con tierra y pasto seco. Papel de diario encima. Sin medidor visible."),
}

# ---------------------------------------------------------------- datos
filas = list(csv.DictReader(open(AQUI / "sellos.csv", encoding="utf-8-sig")))
FOTO = []
for i, r in enumerate(filas, 1):
    n = int(r["foto"][3:8])
    est, obs = ESTADOS[n]
    FOTO.append(dict(i=i, n=n, archivo=r["foto"], fecha=r["fecha"], hora=r["hora"],
                     lat=float(r["latitud"]), lon=float(r["longitud"]),
                     dir=r["direccion"], estado=est, obs=obs))
TOTAL = len(FOTO)


def hexrgb(h):
    h = h.lstrip("#"); return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4))


def font(sz, bold=False):
    for p in ("/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf" if bold else "/usr/share/fonts/truetype/crosextra/Carlito-Regular.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try: return ImageFont.truetype(p, sz)
        except OSError: pass
    return ImageFont.load_default()


# ---------------------------------------------------------------- mapas
def px(lat, lon, z):
    n = 2 ** z
    return ((lon + 180) / 360 * n * 256,
            (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256)


def tesela(z, x, y):
    f = CACHE / f"{z}_{x}_{y}.png"
    if not f.exists():
        d = subprocess.run(["curl", "-s", "-m", "25", "-A", "informe-terreno-cajasmap/1.0",
                            f"https://tile.openstreetmap.org/{z}/{x}/{y}.png"], capture_output=True).stdout
        try: Image.open(io.BytesIO(d)).verify()
        except Exception: raise RuntimeError(f"tesela {z}/{x}/{y} no válida")
        f.write_bytes(d)
    return Image.open(f).convert("RGB")


def mapa_base(x0, y0, x1, y1, z):
    tx0, tx1, ty0, ty1 = int(x0 // 256), int(x1 // 256), int(y0 // 256), int(y1 // 256)
    big = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), "white")
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            big.paste(tesela(z, tx, ty), ((tx - tx0) * 256, (ty - ty0) * 256))
    ox, oy = tx0 * 256, ty0 * 256
    return big.crop((int(x0 - ox), int(y0 - oy), int(x1 - ox), int(y1 - oy)))


def pin(d, x, y, color, r):
    d.ellipse((x - r, y - r, x + r, y + r), fill=hexrgb(color), outline="white", width=max(2, r // 4))


def minimapa(f):
    out = MINI / f"{f['n']:05d}.jpg"
    if out.exists(): return out
    z, W, H = 18, 330, 280
    cx, cy = px(f["lat"], f["lon"], z)
    im = mapa_base(cx - W / 2, cy - H / 2, cx + W / 2, cy + H / 2, z)
    im = im.resize((W * 2, H * 2), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    pin(d, W, H, COLORES[f["estado"]], 22)
    d.ellipse((W - 6, H - 6, W + 6, H + 6), fill="white")
    im.convert("RGB").save(out, quality=82, optimize=True)
    return out


def grupos():
    """Fotos consecutivas a menos de 30 m forman un solo punto del mapa general."""
    gs = []
    for f in FOTO:
        if gs:
            a = gs[-1][-1]
            dist = math.hypot((f["lat"] - a["lat"]) * 111000, (f["lon"] - a["lon"]) * 96000)
            if dist < 30:
                gs[-1].append(f); continue
        gs.append([f])
    return gs


def mapa_general(fotos=None, z=16, S=2, nombre="mapa_general.png", fs=30, rad=13, mx=(45, 150)):
    fotos = fotos or FOTO
    out = TRAB / nombre
    P = [px(f["lat"], f["lon"], z) for f in fotos]
    m = 70 if z <= 16 else 45
    x0, x1 = min(p[0] for p in P) - m - mx[0], max(p[0] for p in P) + m + mx[1]
    y0, y1 = min(p[1] for p in P) - m, max(p[1] for p in P) + m
    im = mapa_base(x0, y0, x1, y1, z)
    im = im.resize((im.width * S, im.height * S), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    pts = [((p[0] - x0) * S, (p[1] - y0) * S) for p in P]
    d.line(pts, fill=(255, 127, 0), width=max(4, fs // 5))
    for f, (a, b) in zip(fotos, pts):
        pin(d, a, b, COLORES[f["estado"]], rad)
    ft = font(fs, True); usados = []
    gs = []
    for f in fotos:
        if gs:
            q = gs[-1][-1]
            if math.hypot((f["lat"] - q["lat"]) * 111000, (f["lon"] - q["lon"]) * 96000) < 30:
                gs[-1].append(f); continue
        gs.append([f])
    for k, g in enumerate(gs):
        ia, ib = fotos.index(g[0]), fotos.index(g[-1])
        a = sum(p[0] for p in pts[ia:ib + 1]) / (ib - ia + 1)
        b = sum(p[1] for p in pts[ia:ib + 1]) / (ib - ia + 1)
        txt = f"{g[0]['n']}" if len(g) == 1 else f"{g[0]['n']}–{g[-1]['n']}"
        tw = d.textlength(txt, font=ft); th = int(fs * 1.2); gap = int(fs * 1.1)
        lado = 1 if k % 2 == 0 else -1
        bx = a + gap if lado > 0 else a - gap - tw - 14
        by = b - th / 2
        paso = th * 0.6
        for _ in range(80):
            rect = (bx, by, bx + tw + 14, by + th)
            if all(rect[2] < u[0] or rect[0] > u[2] or rect[3] < u[1] or rect[1] > u[3] for u in usados): break
            by += paso if k % 4 < 2 else -paso
        usados.append((bx, by, bx + tw + 14, by + th))
        d.line((a, b, bx if lado > 0 else bx + tw + 14, by + th / 2), fill=(60, 60, 60), width=3)
        d.rectangle((bx, by, bx + tw + 14, by + th), fill="white", outline=(60, 60, 60), width=3)
        d.text((bx + 7, by), txt, fill="black", font=ft)
    im.convert("RGB").save(out.with_suffix(".jpg"), quality=88)
    return out.with_suffix(".jpg"), gs


# ---------------------------------------------------------------- docx
def sombrear(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    for e in tcPr.findall(qn("w:shd")): tcPr.remove(e)
    s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), color.lstrip("#"))
    tcPr.append(s)


def margenes(cell, t=60, b=60, l=90, r=90):
    tcPr = cell._tc.get_or_add_tcPr()
    m = OxmlElement("w:tcMar")
    for k, v in (("top", t), ("left", l), ("bottom", b), ("right", r)):
        e = OxmlElement(f"w:{k}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); m.append(e)
    tcPr.append(m)


def ancho(cell, cm):
    cell.width = Cm(cm)


def fijar_tabla(t, anchos):
    t.autofit = False
    tblPr = t._tbl.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    for row in t.rows:
        for c, w in zip(row.cells, anchos): c.width = Cm(w)


def no_partir(row):
    trPr = row._tr.get_or_add_trPr()
    e = OxmlElement("w:cantSplit"); trPr.append(e)


def mantener_con_siguiente(p):
    p.paragraph_format.keep_with_next = True


def enlace(par, url, texto):
    rid = par.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), rid)
    r = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
    c = OxmlElement("w:color"); c.set(qn("w:val"), "0563C1"); rPr.append(c)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), "18"); rPr.append(sz)
    r.append(rPr); t = OxmlElement("w:t"); t.text = texto; r.append(t); h.append(r)
    par._p.append(h)


def texto(par, s, bold=False, size=9, color=None, italic=False):
    r = par.add_run(s); r.bold = bold; r.italic = italic; r.font.size = Pt(size)
    if color: r.font.color.rgb = RGBColor(*hexrgb(color))
    return r


def parrafo(cell, first=False, espacio=2):
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    p.paragraph_format.space_after = Pt(espacio); p.paragraph_format.space_before = Pt(0)
    return p


def foto_web(f):
    out = FOTOS_W / f"{f['n']:05d}.jpg"
    if not out.exists():
        im = ImageOps.exif_transpose(Image.open(FOTOS / f["archivo"])).convert("RGB")
        im.thumbnail((720, 960)); im.save(out, quality=72, optimize=True)
    return out


def contar():
    c = {k: 0 for k in COLORES}
    for f in FOTO: c[f["estado"]] += 1
    return c


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.6); sec.top_margin = Cm(1.4); sec.bottom_margin = Cm(1.3)
    st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    # pie de página
    fp = sec.footer.paragraphs[0]
    texto(fp, "Áreas Verdes · Municipalidad de La Serena · Informe CAJAS MAP · Mapas © colaboradores de OpenStreetMap", size=8, color="#777777")

    # ---- página 1: portada y resumen
    p = doc.add_paragraph(); texto(p, "Informe de visita en terreno — CAJAS MAP", True, 22, "#1b4d2e")
    p.paragraph_format.space_after = Pt(2)
    p = doc.add_paragraph()
    texto(p, f"Av. José Manuel Balmaceda, La Serena · Visita del {FOTO[0]['fecha']} · {FOTO[0]['hora']} a {FOTO[-1]['hora']} · {TOTAL} fotografías", size=11, color="#555555")
    p.paragraph_format.space_after = Pt(10)

    h = doc.add_paragraph(); texto(h, "Resumen por estado", True, 13, "#1b4d2e")
    cont = contar()
    t = doc.add_table(rows=1, cols=3); t.style = "Table Grid"
    for c, s in zip(t.rows[0].cells, ("Estado", "Fotos", "Qué significa")):
        sombrear(c, "#e6f0e9"); texto(parrafo(c, True), s, True, 10)
    sig = {CC: "Se ve la caja con su tapa puesta.",
           CA: "Se ve la caja con la tapa levantada o torcida, sin medidor a la vista.",
           MV: "Se ve el medidor de agua.",
           ST: "Solo el marco o la cavidad, sin tapa, y el medidor no se ve.",
           EN: "Solo tierra o arena: la caja está cubierta o enterrada."}
    for k in COLORES:
        r = t.add_row().cells
        sombrear(r[0], COLORES[k]); texto(parrafo(r[0], True), k, True, 10, "#ffffff")
        texto(parrafo(r[1], True), str(cont[k]), size=10)
        texto(parrafo(r[2], True), sig[k], size=10)
    r = t.add_row().cells
    texto(parrafo(r[0], True), "Total", True, 10); texto(parrafo(r[1], True), str(TOTAL), True, 10)
    fijar_tabla(t, [4.2, 1.8, 11.8])

    h = doc.add_paragraph(); h.paragraph_format.space_before = Pt(12)
    texto(h, "Cómo se hizo", True, 13, "#1b4d2e")
    for s in ("Cada foto trae un sello con fecha, hora, coordenadas GPS y dirección. De ahí salen los datos de cada ficha y la ubicación en los mapas.",
              "La ubicación es la del teléfono al sacar la foto, no la de la caja: el punto puede quedar a unos metros de la caja real.",
              "Los estados y las observaciones son una primera propuesta a partir de las fotos. Se pueden editar directamente en este documento.",
              "Faltan las fotos TC_00105 y TC_00106, que no venían en la carpeta entregada."):
        p = doc.add_paragraph(style="List Bullet"); texto(p, s, size=10.5); p.paragraph_format.space_after = Pt(3)

    h = doc.add_paragraph(); h.paragraph_format.space_before = Pt(10)
    texto(h, "Observaciones generales", True, 13, "#1b4d2e")
    t = doc.add_table(rows=1, cols=1); t.style = "Table Grid"
    c = t.rows[0].cells[0]; sombrear(c, "#fffbe0"); t.rows[0].height = Cm(4.5)
    texto(parrafo(c, True), "(Espacio para escribir observaciones generales de la visita.)", italic=True, color="#777777", size=10)
    fijar_tabla(t, [17.8])

    # ---- página 2: mapa general
    doc.add_page_break()
    mg, gs = mapa_general()
    p = doc.add_paragraph(); texto(p, "Mapa del recorrido", True, 16, "#1b4d2e"); p.paragraph_format.space_after = Pt(2)
    p = doc.add_paragraph(); texto(p, "Cada círculo es una foto, con el color de su estado. La línea naranja sigue el orden en que se sacaron. Los números son los de las fotos (TC_000xx).", size=9.5, color="#555555")
    p.paragraph_format.space_after = Pt(4)
    t = doc.add_table(rows=1, cols=2)
    izq, der = t.rows[0].cells
    iw, ih = Image.open(mg).size
    wcm = 9.7; hcm = wcm * ih / iw
    if hcm > 21.5: hcm = 21.5; wcm = hcm * iw / ih
    parrafo(izq, True).add_run().add_picture(str(mg), width=Cm(wcm), height=Cm(hcm))
    # leyenda + lista de puntos
    texto(parrafo(der, True), "Leyenda", True, 10, "#1b4d2e")
    for k, col in COLORES.items():
        p = parrafo(der, espacio=1); texto(p, "● ", True, 12, col); texto(p, k, size=9.5)
    p = parrafo(der, espacio=2); p.paragraph_format.space_before = Pt(6)
    texto(p, "Puntos del recorrido", True, 10, "#1b4d2e")
    for g in gs:
        a, b = g[0], g[-1]
        rango = f"{a['n']}" if len(g) == 1 else f"{a['n']}–{b['n']}"
        dirs = []
        for f in g:
            if f["dir"] not in dirs: dirs.append(f["dir"])
        p = parrafo(der, espacio=1)
        texto(p, f"{rango}  ", True, 8.5); texto(p, f"{a['hora'][:5]} · {dirs[0].replace('Av. José Manuel ', '')}", size=8.5)
    fijar_tabla(t, [10.4, 7.4])

    # ---- detalle tramo norte
    doc.add_page_break()
    norte = [f for f in FOTO if f["n"] <= 99]
    md, _ = mapa_general(norte, z=18, S=1, nombre="mapa_norte.png", fs=17, rad=8, mx=(60, 150))
    p = doc.add_paragraph(); texto(p, "Detalle del tramo norte (fotos 69 a 99)", True, 16, "#1b4d2e"); p.paragraph_format.space_after = Pt(2)
    p = doc.add_paragraph(); texto(p, "Acercamiento de la zona con más fotos. Mismos colores y números que el mapa anterior.", size=9.5, color="#555555")
    iw, ih = Image.open(md).size
    wcm = 14.0; hcm = wcm * ih / iw
    if hcm > 22.0: hcm = 22.0; wcm = hcm * iw / ih
    pc = doc.add_paragraph(); pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pc.add_run().add_picture(str(md), width=Cm(wcm), height=Cm(hcm))

    # ---- fichas
    doc.add_page_break()
    p = doc.add_paragraph(); texto(p, "Fichas por fotografía", True, 16, "#1b4d2e")
    p = doc.add_paragraph(); texto(p, "Ordenadas por hora. El estado y las observaciones se pueden editar. El mini mapa muestra dónde se sacó la foto.", size=9.5, color="#555555")
    for k, f in enumerate(FOTO):
        col = COLORES[f["estado"]]
        t = doc.add_table(rows=2, cols=3); t.style = "Table Grid"
        top = t.rows[0].cells[0].merge(t.rows[0].cells[2])
        sombrear(top, col); margenes(top, 40, 40)
        pp = parrafo(top, True, 0)
        texto(pp, f"Foto {f['n']:05d}   ·   {f['i']} de {TOTAL}   ·   {f['estado'].upper()}", True, 10.5, "#ffffff")
        c0, c1, c2 = t.rows[1].cells
        for c in (c0, c1, c2): margenes(c, 70, 70, 90, 90); c.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        parrafo(c0, True, 0).add_run().add_picture(str(foto_web(f)), width=Cm(4.9))
        texto(parrafo(c1, True), "Fecha y hora", True, 8.5, "#666666")
        texto(parrafo(c1, espacio=4), f"{f['fecha']}, {f['hora']}", size=10)
        texto(parrafo(c1), "Coordenadas (del sello)", True, 8.5, "#666666")
        texto(parrafo(c1, espacio=4), f"{f['lat']:.6f}, {f['lon']:.6f}", size=10)
        texto(parrafo(c1), "Dirección", True, 8.5, "#666666")
        texto(parrafo(c1, espacio=4), f["dir"], size=10)
        pe = parrafo(c1, espacio=4); enlace(pe, f"https://www.google.com/maps?q={f['lat']:.6f},{f['lon']:.6f}", "Abrir en Google Maps")
        texto(parrafo(c1), "Observaciones", True, 8.5, "#666666")
        po = parrafo(c1, espacio=0); texto(po, f["obs"], size=10)
        sombrear(c1, "#fffef4")
        parrafo(c2, True, 0).add_run().add_picture(str(minimapa(f)), width=Cm(4.9))
        texto(parrafo(c2, espacio=0), "Ubicación de la foto", size=7.5, color="#777777", italic=True)
        fijar_tabla(t, [5.4, 7.0, 5.4])
        no_partir(t.rows[1]); mantener_con_siguiente(top.paragraphs[0])
        sp = doc.add_paragraph(); sp.paragraph_format.space_after = Pt(0); sp.paragraph_format.space_before = Pt(0)
        for r in sp.runs: r.font.size = Pt(4)
        sp.paragraph_format.line_spacing = Pt(6)
    doc.save(SALIDA)
    print("listo:", SALIDA, SALIDA.stat().st_size // 1024, "KB;", cont)


build()
