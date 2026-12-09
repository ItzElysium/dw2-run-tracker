"""Lee la pantalla "Run Summary" de DW2 Online a partir de una captura de la ventana."""
import re
from PIL import Image

_ocr = None


_v3 = None


def ocr_motor():
    """RapidOCR 3.x (Python 3.8-3.14); si no está, la versión antigua rapidocr_onnxruntime."""
    global _ocr, _v3
    if _ocr is None:
        import logging as _lg
        try:
            from rapidocr import RapidOCR
            _v3 = True
        except ImportError:
            from rapidocr_onnxruntime import RapidOCR
            _v3 = False
        _ocr = RapidOCR()
        _lg.getLogger("RapidOCR").setLevel(_lg.WARNING)
    return _ocr


def leer(img):
    """Devuelve [(x0, y0, x1, y1, texto, confianza)] de una imagen PIL."""
    import numpy as np
    motor = ocr_motor()
    arr = np.array(img.convert("RGB"))
    if _v3:
        r = motor(arr, use_det=True, use_cls=True, use_rec=True)
        trios = zip(r.boxes, r.txts, r.scores) if r.txts else []
    else:
        res, _ = motor(arr)
        trios = res or []
    out = []
    for box, txt, conf in trios:
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        out.append((float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys)), str(txt).strip(), float(conf)))
    return out


def _cy(t):
    return (t[1] + t[3]) / 2


LV = re.compile(r"\bL[vyuVY4]?\.\s*(\d{1,3})|\bL[vyuVY]\s*(\d{1,3})")


def _lv(m):
    return int(m.group(1) or m.group(2))
CANT = re.compile(r"^[xX×](\d{1,4})$")


def es_resumen(textos):
    return any("run summary" in t[4].lower() for t in textos)


def piso_hud(img):
    """Lee el cuadro de piso del HUD dentro del domain ("Web 1F"). Devuelve (tema, piso) o None."""
    W, H = img.size
    zona = img.crop((int(W * 0.18), int(H * 0.03), int(W * 0.45), int(H * 0.22)))
    esc = max(1.0, 700 / zona.width)
    if esc > 1:
        zona = zona.resize((int(zona.width * esc), int(zona.height * esc)), Image.LANCZOS)
    txt = " ".join(t[4] for t in leer(zona))
    m = re.search(r"([A-Za-z][A-Za-z ]{1,14}?)\s*(\d{1,3})\s*[Ff]\b", txt)
    if m:
        return m.group(1).strip(), int(m.group(2))
    return None


def _numero(s):
    s = s.replace(",", "").replace(".", "").replace(" ", "")
    m = re.search(r"[+-]?\d+", s)
    return int(m.group()) if m else None


def _releer_numero(img, x0, y0, x1, y1):
    """Relee una zona chica (los números de Floors/Battles) solo con el reconocedor."""
    import numpy as np, unicodedata
    x0, y0, x1, y1 = map(int, (max(0, x0), max(0, y0), min(img.width, x1), min(img.height, y1)))
    if x1 - x0 < 5 or y1 - y0 < 5:
        return None
    rec = np.array(img.crop((x0, y0, x1, y1)).convert("RGB"))
    motor = ocr_motor()
    try:
        if _v3:
            r = motor(rec, use_det=False, use_cls=False, use_rec=True)
            txt = r.txts[0] if r.txts else ""
        else:
            res, _ = motor.text_recognizer([rec[:, :, ::-1].copy()])
            txt = res[0][0] if res else ""
    except Exception:
        return None
    txt = unicodedata.normalize("NFKC", str(txt))
    m = re.search(r"\d+", txt)
    return int(m.group()) if m else None


def parsear(img, textos, mercado):
    """Convierte los textos del Run Summary en una run: domain, nivel, stats y loot."""
    anc = next((t for t in textos if "run summary" in t[4].lower()), None)
    if not anc:
        return None
    h = anc[3] - anc[1]                     # alto de una línea de título
    x0 = anc[0]
    run = {"domain": None, "lv": None, "floors": None, "battles": None, "exp": None, "bits": None, "loot": []}

    # encabezado: "SCSI Domain Lv. 40" a la derecha del título
    cab, borde = [], anc[2]
    for t in sorted([t for t in textos if abs(_cy(t) - _cy(anc)) < h * 0.6 and t[0] > anc[2]], key=lambda t: t[0]):
        if cab and t[0] - borde > 4 * h:
            break                            # hueco grande: ya no es el encabezado del resumen
        if not cab and t[0] - anc[2] > 45 * h:
            break
        cab.append(t)
        borde = t[2]
    txt = " ".join(t[4] for t in cab)
    m = LV.search(txt)
    if m:
        run["lv"] = _lv(m)
        nom = txt[:m.start()].strip()
    else:
        nom = txt
    run["domain"] = mercado.nombre_domain(re.sub(r"^[^A-Za-z]*", "", nom).replace("5C", "SC")) or nom or None
    der = max([t[2] for t in cab], default=anc[2] + 20 * h)
    ancho = der - x0
    corte = x0 + 0.60 * ancho                # columna izquierda (lista de loot)

    # fila de stats
    labels = {t[4].lower(): t for t in textos if t[4].lower() in ("floors", "battles", "exp", "repair")}
    if labels:
        fy = _cy(next(iter(labels.values())))
        fila = sorted([t for t in textos if abs(_cy(t) - fy) < h * 0.8], key=lambda t: t[0])
        nums = [t for t in fila if re.search(r"\d", t[4])]
        if "exp" in labels:
            e = [t for t in nums if t[0] > labels["exp"][2] and t[0] < labels["exp"][2] + 0.2 * ancho]
            run["exp"] = _numero(e[0][4]) if e else None
            b = [t for t in nums if t[0] > labels["exp"][2] + 0.1 * ancho
                 and ("repair" not in labels or t[0] < labels["repair"][0]) and t[0] < der]
            b = [t for t in b if "+" in t[4]] or b          # el icono de moneda a veces se lee como "0"
            run["bits"] = _numero(b[-1][4]) if b else None
        if "exp" in labels and "repair" in labels:
            corte = (labels["exp"][0] + labels["repair"][0]) / 2 - 0.01 * ancho
        orden = sorted(labels.values(), key=lambda t: t[0])
        for k in ("floors", "battles"):
            if k in labels:
                L = labels[k]
                sig = [t[0] for t in orden if t[0] > L[2]]
                lim = (sig[0] - 0.025 * ancho) if sig else L[2] + 0.12 * ancho
                cand = [t for t in nums if L[2] < t[0] < lim]
                run[k] = _numero(cand[0][4]) if cand else _releer_numero(
                    img, lim - 0.07 * ancho, L[1] - h * 0.15, lim, L[3] + h * 0.15)
        ytop = max(t[3] for t in fila)
    else:
        ytop = anc[3] + 2 * h

    izq = [t for t in textos if t[0] < corte and t[1] > ytop - h * 0.2]
    def label(nombre):
        c = [t for t in izq if t[4].strip().lower() == nombre and t[0] < x0 + 0.08 * ancho]
        return min(c, key=lambda t: t[1]) if c else None
    lp, ld, li = label("parts"), label("domains"), label("items")
    if li:
        ytop = li[3]
    fin = min([t[1] for t in textos if re.search(r"merit|enemies beaten|promotion|tamer l", t[4].lower())
               and t[1] > ytop] + [img.height])

    def filas(y_ini, y_fin):
        sel = sorted([t for t in izq if y_ini < _cy(t) < y_fin and t[4].lower() not in ("parts", "domains", "items")],
                     key=_cy)
        grupos = []
        for t in sel:
            if grupos and abs(_cy(grupos[-1][-1]) - _cy(t)) < h * 0.6:
                grupos[-1].append(t)
            else:
                grupos.append([t])
        return [sorted(g, key=lambda t: t[0]) for g in grupos]

    lim_items = min([y for y in (lp and lp[1], ld and ld[1], fin) if y])
    for g in filas(ytop, lim_items):
        cant = 1
        partes = []
        for t in g:
            m = CANT.match(t[4].replace(" ", ""))
            if m:
                cant = int(m.group(1))
            elif t[2] - t[0] > h * 1.2:      # descarta textos sueltos del fondo
                partes.append(t[4])
        if not partes:
            continue
        tiene_cant = any(CANT.match(t[4].replace(" ", "")) for t in g)
        crudo = " ".join(partes)
        nombre = None
        for k in range(len(partes), 0, -1):      # textos del fondo pueden pegarse a la derecha del nombre
            nombre = mercado.nombre_obj(" ".join(partes[:k]))
            if nombre:
                crudo = " ".join(partes[:k])
                break
        if not tiene_cant and nombre:                   # el "xN" a veces no se detecta: se relee esa zona
            ya, yb = min(t[1] for t in g), max(t[3] for t in g)
            n = _releer_numero(img, corte - 0.075 * ancho, ya - h * 0.15, corte - 0.005 * ancho, yb + h * 0.15)
            if n:
                cant, tiene_cant = n, True
        if not tiene_cant and not nombre:
            continue                         # texto del fondo (nombres de jugadores, NPCs)
        run["loot"].append({"tipo": None, "nombre": nombre or crudo, "cant": cant, "leido": crudo,
                            "dudoso": nombre is None})

    def con_nivel(g):
        txt = " ".join(t[4] for t in g)
        m = LV.search(txt)
        rar = next((r for r in ("Basic", "Common", "Rare") if r.lower() in txt.lower()), None)
        glit = "glitched" in txt.lower()
        nom = txt[:m.start()] if m else txt
        nom = re.sub(r"^[^A-Za-z]+|[^A-Za-z)]+$", "", nom.replace("Glitched", "")).strip()
        return nom, (_lv(m) if m else None), rar, glit

    if lp:
        y_fin = ld[1] if ld else fin
        for g in filas(lp[3], y_fin):
            nom, lv, rar, glit = con_nivel(g)
            txt = " ".join(t[4] for t in g)
            if nom and lv is None and rar is None:   # parte salvageada: muestra "+N shards" en vez de Lv./rareza
                nom = re.sub(r"\s*\+\s*\d.*$", "", nom).strip()
                real = mercado.nombre_parte(nom)
                run["loot"].append({"tipo": "parte", "nombre": real or nom, "salvageada": True, "leido": nom})
                continue
            if nom:
                real = mercado.nombre_parte(nom)
                run["loot"].append({"tipo": "parte", "nombre": real or nom, "lv": lv, "rareza": rar,
                                    "glitched": glit, "leido": nom, "dudoso": real is None})
    if ld:
        for g in filas(ld[3], fin):
            nom, lv, rar, glit = con_nivel(g)
            if nom:
                real = mercado.nombre_domain(nom)
                run["loot"].append({"tipo": "domain", "nombre": real or nom, "lv": lv, "rareza": rar,
                                    "glitched": glit, "leido": nom, "dudoso": real is None})
    run["_geo"] = {"corte": corte, "der": der, "ytop": ytop, "fin": fin, "h": h}
    return run


def leer_panel_parte(textos, geo, mercado):
    """Panel derecho (ítem seleccionado): si es una parte, devuelve (nombre, [(mod_id, tier)])."""
    der = [t for t in textos if t[0] > geo["corte"] and geo["ytop"] < t[1] < geo["fin"]]
    if not der:
        return None
    der.sort(key=lambda t: (round(_cy(t) / geo["h"]), t[0]))
    nombre = None
    for t in der:
        n = mercado.nombre_obj(t[4], 0.85)
        if n and mercado.es_parte(n):
            nombre = n
            break
    if not nombre:
        return None
    mods = []
    for t in der:
        mid = mercado.nombre_mod(t[4])
        if mid is None or not re.search(r"\d", t[4] + "".join(u[4] for u in der if abs(_cy(u) - _cy(t)) < geo["h"] * 0.6)):
            continue
        nums = re.findall(r"\d+(?:\.\d+)?", t[4])
        if not nums:   # el valor puede venir en otro texto de la misma línea
            misma = [u for u in der if abs(_cy(u) - _cy(t)) < geo["h"] * 0.6 and u is not t]
            nums = [x for u in misma for x in re.findall(r"\d+(?:\.\d+)?", u[4])]
        T = mercado.tier_de(mid, float(nums[0])) if nums else None
        tm = re.search(r"\bT([1-5])\b", " ".join(u[4] for u in der if abs(_cy(u) - _cy(t)) < geo["h"] * 0.6))
        if tm:
            T = int(tm.group(1))
        if (mid, T) not in mods:
            mods.append((mid, T))
    if not nombre or not mods:
        return None
    return nombre, mods


def _clave(e):
    return (e.get("tipo"), e["nombre"].lower(), e.get("lv"), e.get("rareza"), bool(e.get("salvageada")))


def mezclar(run, nueva):
    """Junta lo leído en una captura nueva del mismo resumen (la lista se puede desplazar).
    Devuelve True si apareció algo nuevo."""
    cambio = False
    for k in ("domain", "lv", "floors", "battles", "exp", "bits"):
        if run.get(k) is None and nueva.get(k) is not None:
            run[k] = nueva[k]; cambio = True
    vistos = {}
    for e in run["loot"]:
        vistos.setdefault(_clave(e), []).append(e)
    usados = {}
    for e in nueva["loot"]:
        if e.get("dudoso"):
            continue
        k = _clave(e)
        i = usados.get(k, 0)
        usados[k] = i + 1
        lista = vistos.get(k, [])
        if i < len(lista):
            viejo = lista[i]
            if e.get("cant", 1) > viejo.get("cant", 1):
                viejo["cant"] = e["cant"]; cambio = True
        else:
            run["loot"].append(e); cambio = True
    return cambio


UNION = [re.compile(r"([A-Za-z][A-Za-z0-9\-\. ]{1,20}?)\s+L[vyu]\.?\s*(\d{1,3})\s+joined\s+the\s+Digi", re.I),
         re.compile(r"([A-Za-z][A-Za-z0-9\-\. ]{1,20}?)\s+joins\s+the\s+party", re.I)]
CONFIRMA = re.compile(r"sent\s*to\s*st|to\s*stor|joins?\s*(the|your)\s*part|joined\s*(the|your)", re.I)
OFRECE = re.compile(r"wants\s*to(\s*jo)?|to\s*join\s*your", re.I)


def capturas_en_pantalla(img, mercado):
    """Avisos de captura en batalla. En DW2 Online el nombre va en una pestaña encima del mensaje:
         [Penguinmon]  "It wants to join your party"   -> ofrece unirse
         [Penguinmon]  "was sent to Storage."          -> se unió (va al storage)
    Devuelve (confirmados, ofertas, niveles, pistas):
      confirmados/ofertas: [especie]; niveles: {especie: nivel} leído del panel de batalla ("Vac L1")."""
    W = img.width
    esc = img if W <= 1600 else img.resize((1600, int(img.height * 1600 / W)))
    textos = leer(esc)
    confirmados, ofertas, niveles = [], [], {}

    def nombre_encima(t):
        h = t[3] - t[1]
        cand = [u for u in textos if u is not t and -0.35 * h <= t[1] - u[3] < 1.6 * h and t[1] > u[1]
                and abs(u[0] - t[0]) < 3 * h]
        for u in sorted(cand, key=lambda u: t[1] - u[3]):
            sp = mercado.nombre_especie(u[4])
            if sp:
                return sp
        return None

    for t in textos:
        if CONFIRMA.search(t[4]) and not OFRECE.search(t[4]):
            sp = nombre_encima(t)
            if sp:
                confirmados.append(sp)
        elif OFRECE.search(t[4]):
            sp = nombre_encima(t)
            if sp:
                ofertas.append(sp)
        sp = mercado.nombre_especie(t[4]) if len(t[4]) > 3 else None
        if sp:     # panel de batalla: "Penguinmon  Vac L1"
            h = t[3] - t[1]
            for u in textos:
                if u is not t and abs((u[1] + u[3]) / 2 - (t[1] + t[3]) / 2) < 0.6 * h and 0 < u[0] - t[2] < 4 * h:
                    m = re.search(r"\bL\s*(\d{1,3})\b", u[4])
                    if m:
                        niveles[sp] = int(m.group(1))
    txt = " ".join(t[4] for t in textos)
    for rx in UNION:                         # formatos alternativos ("X Lv. 5 joined the Digi-Lab.")
        for m in rx.finditer(txt):
            sp = mercado.nombre_especie(m.group(1))
            if sp:
                confirmados.append(sp)
                if rx.groups > 1:
                    niveles[sp] = int(m.group(2))
    pistas = [t[4] for t in textos if re.search(r"join|digi-?lab|party|wild|recruit|storage", t[4], re.I)]
    return confirmados, ofertas, niveles, pistas


def sprites_mercado(img, textos, mercado):
    """Tarjetas del mercado de Digimon: nombre de especie con "Lv. N" debajo y el modelo encima.
    Devuelve [(especie, imagen RGBA cuadrada)] recortadas de la propia pantalla del jugador."""
    from PIL import Image as _I
    import difflib as _d, statistics as _st
    noms = {v.lower(): v for v in mercado.SP.values()}
    tarjetas = []
    for t in textos:
        h = t[3] - t[1]
        if h < 8:
            continue
        debajo = [u for u in textos if u is not t and -0.35 * h < u[1] - t[3] < h * 0.8
                  and abs(u[0] - t[0]) < h * 0.6 and re.match(r"\s*L[vyu4]\.?\s*\d", u[4])]
        c = _d.get_close_matches(t[4].strip().lower(), noms.keys(), 1, 0.85) if debajo else []
        if c:
            tarjetas.append((t, noms[c[0]]))
    if not tarjetas:
        return []
    # separación entre tarjetas vecinas de la misma fila = ancho de tarjeta + hueco
    pasos = []
    for t, _ in tarjetas:
        h = t[3] - t[1]
        dx = [u[0] - t[0] for u, _ in tarjetas if u is not t and abs(u[1] - t[1]) < h and u[0] > t[0]]
        if dx:
            pasos.append(min(dx))
    paso = _st.median(pasos) if pasos else 7.6 * _st.median(t[3] - t[1] for t, _ in tarjetas)
    out, vistos = [], set()
    for t, sp in tarjetas:
        if sp in vistos:
            continue
        x0 = int(t[0] - 0.03 * paso)
        x1 = int(x0 + 0.905 * paso)
        y1 = int(t[1] - 0.02 * paso)
        y0 = int(y1 - 0.74 * paso)
        if x0 < 0 or y0 < 0 or x1 > img.width:
            continue
        m = max(3, int(paso * 0.03))          # sin el borde de la tarjeta (amarillo/verde al seleccionarla)
        zona = img.crop((x0 + m, y0 + m, x1 - m, y1)).convert("RGB")
        px = zona.load()
        W, H = zona.size
        mask = _I.new("L", zona.size, 0)
        mp = mask.load()
        for y in range(H):
            for x in range(W):
                r, g, b = px[x, y]
                fondo = max(r, g, b) < 45 or (g - r > 10 and g - b > 4 and max(r, g, b) < 115)
                if y > H * 0.7 and g > r * 1.35 and g > b * 1.1:
                    fondo = True              # plataforma verde bajo los pies
                if not fondo:
                    mp[x, y] = 255
        caja = mask.getbbox()
        if not caja or (caja[2] - caja[0]) * (caja[3] - caja[1]) < W * H * 0.02:
            continue
        lado = int(max(caja[2] - caja[0], caja[3] - caja[1]) * 1.08) + 2
        cx, cy = (caja[0] + caja[2]) // 2, (caja[1] + caja[3]) // 2
        box = (cx - lado // 2, cy - lado // 2, cx - lado // 2 + lado, cy - lado // 2 + lado)
        rgba = zona.convert("RGBA")
        rgba.putalpha(mask)
        cuadro = _I.new("RGBA", (lado, lado), (0, 0, 0, 0))
        cuadro.paste(rgba.crop(box), (0, 0))
        out.append((sp, cuadro.resize((96, 96), _I.LANCZOS)))
        vistos.add(sp)
    return out
