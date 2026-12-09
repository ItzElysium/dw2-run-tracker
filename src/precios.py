"""Precios del mercado de DW2 Online (dw2o.cc) expresados en monedas del juego (toys).

Base interna: Toy Car = 1. Se muestra en Toy Plane y en desglose Plane/Boat/Tank/Truck/Car.
"""
import json, math, os, statistics, time, urllib.request, difflib, re, collections
from i18n import tr

API = "https://dw2o.cc/api/v1/"
CACHE_MIN = 10 * 60          # no pedir datos mas seguido que cada 10 min (servidor de fans)
MIN_VENTAS = 20              # rotacion minima en 14 dias para contar un objeto

CORE = ["Toy Car", "Toy Truck", "Toy Tank", "Toy Boat", "Toy Plane",
        "Microprocessor", "Circuit Board", "Binary Shard", "Digi-Egg", "DNA-UpChip"]
DESGLOSE = [("Toy Plane", "Plane"), ("Toy Boat", "Boat"), ("Toy Tank", "Tank"),
            ("Toy Truck", "Truck"), ("Toy Car", "Car")]
RAREZA = {"basic": 0, "common": 1, "rare": 2}

# Mods nuevos que meta.json aun no nombra (los mismos que usa la consulta de Excel)
MODS_NUEVOS = {185: "Bits", 186: "EXP", 187: "Stat chip find", 188: "Toy find",
    189: "Duplicate toy drops", 190: "Duplicate stat chip drops", 191: "Duplicate material drops",
    192: "Lucky chest", 193: "Coloured chest odds", 194: "Chest bits", 195: "Fragment find",
    196: "Domain level up chance", 197: "Threat rewards", 198: "Domain item find",
    199: "Part rarity", 200: "Domain item rarity", 201: "Glitched duplicate",
    202: "Gift keeper chance", 203: "Gift accept chance", 204: "Twin Roll chance",
    205: "Self repair chance", 206: "Floor heal"}

# Regla de partes acordada con el usuario
MODS_TOP = {"Reserve EXP", "EXP", "Toy find", "Twin Roll chance", "Gift accept chance"}
MODS_T12 = {"Duplicate stat chip drops", "Duplicate toy drops", "Gift keeper chance"}


def _wmed(vals):
    vals = sorted(vals)
    tot = sum(w for _, w in vals)
    acc = 0
    for v, w in vals:
        acc += w
        if acc >= tot / 2:
            return v


class Mercado:
    def __init__(self, carpeta):
        self.carpeta = carpeta
        os.makedirs(carpeta, exist_ok=True)
        self.cargado_en = 0
        self.cargar()

    # ---------- datos ----------
    def _json(self, nombre, forzar=False):
        p = os.path.join(self.carpeta, nombre)
        viejo = not os.path.exists(p) or time.time() - os.path.getmtime(p) > CACHE_MIN
        if viejo or forzar:
            try:
                req = urllib.request.Request(API + nombre, headers={"User-Agent": "DW2RunTracker/1.0"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = r.read()
                json.loads(data)
                with open(p + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(p + ".tmp", p)
            except Exception as e:
                if not os.path.exists(p):
                    raise RuntimeError(tr("error_precios", e=e))
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    def actualizar_si_toca(self):
        if time.time() - self.cargado_en > CACHE_MIN:
            self.cargar()

    def cargar(self):
        m = self._json("market.json")
        t = self._json("meta.json")
        self.generado = m.get("generated_at")
        self.I = t["items"]
        self.TH = t["themes"]
        self.SP = t.get("species", {})
        self.stages = t.get("stages", ["Rookie", "Champion", "Ultimate", "Mega"])
        self.A = t["affixes"]
        self.rare_words = set(w.lower() for w in (t.get("rare1", []) + t.get("rare2", [])))
        self.byname = {v[0].lower(): int(k) for k, v in self.I.items()}
        self.S = [dict(zip(m["sales_fields"], r)) for r in m["sales_14d"]]
        self.L = [dict(zip(m["fields"], r)) for r in m["listings"]]
        self.cid = {c: self.byname[c.lower()] for c in CORE if c.lower() in self.byname}
        self.idc = {v: k for k, v in self.cid.items()}
        self._tasas()
        self._mods()
        self.ventas_item = collections.Counter()
        for r in self.S:
            self.ventas_item[(r["kind"], r["item"])] += r["sales"]
        self.cargado_en = time.time()

    def _tasas(self):
        pares = [(self.idc[r["item"]], self.idc[r["price_item"]], math.log(r["median"]), math.sqrt(r["sales"]))
                 for r in self.S if r["kind"] == 3 and r["item"] in self.idc and r["price_item"] in self.idc
                 and r["median"] and r["median"] > 0 and r["sales"] >= 10]
        x = {c: 0.0 for c in self.cid}
        for _ in range(2000):
            for c in list(self.cid)[1:]:
                num = den = 0.0
                for a, b, lr, w in pares:
                    if a == c:
                        num += w * (x[b] + lr); den += w
                    elif b == c:
                        num += w * (x[a] - lr); den += w
                if den:
                    x[c] = num / den
        self.tasa = {c: math.exp(v) for c, v in x.items()}

    def _mods(self):
        """Nombre de cada mod y rangos de valor por tier (T1 = mejor)."""
        self.mod_nombre = {}
        self.mod_rangos = collections.defaultdict(dict)   # id -> {T: (lo, hi)}
        for k, v in self.A.items():
            self.mod_nombre[int(k)] = v[0]
            for i, rg in enumerate(v[3] or []):
                if rg:
                    self.mod_rangos[int(k)][i + 1] = tuple(rg)
        for k, n in MODS_NUEVOS.items():
            self.mod_nombre.setdefault(k, n)
        # rangos que meta no trae: se deducen de las publicaciones
        obs = collections.defaultdict(list)
        for r in self.L:
            a, tiers = r.get("affixes") or [], r.get("tiers") or []
            for i in range(len(a) // 2):
                if i < len(tiers):
                    obs[(a[2 * i], 5 - tiers[i])].append(a[2 * i + 1])
        for (mid, T), vals in obs.items():
            if T not in self.mod_rangos[mid] and vals:
                self.mod_rangos[mid][T] = (min(vals), max(vals))
        self.mod_por_nombre = {n.lower(): i for i, n in self.mod_nombre.items()}

    # ---------- conversion ----------
    def en_car(self, price_item, count):
        n = self.idc.get(price_item)
        return count * self.tasa[n] if n else None

    def plane(self, car):
        return car / self.tasa["Toy Plane"]

    def desglose(self, car):
        if car is None:
            return "?"
        out, resto = [], car
        for n, ab in DESGLOSE:
            k = int(resto // self.tasa[n] + 1e-9)
            if k:
                out.append(f"{k} {ab}")
                resto -= k * self.tasa[n]
        return ", ".join(out) or tr("menos_car")

    def tasas_texto(self):
        p = self.tasa["Toy Plane"]
        return [f"1 Plane = {p / self.tasa[n]:.1f} {ab}" for n, ab in DESGLOSE[1:]] + \
               [f"1 Microprocessor = {self.tasa['Microprocessor']:.1f} Car"]

    # ---------- nombres ----------
    def nombre_obj(self, texto, cutoff=0.72):
        t = texto.strip().lower()
        if t in self.byname:
            return self.I[str(self.byname[t])][0]
        c = difflib.get_close_matches(t, self.byname.keys(), 1, cutoff)
        return self.I[str(self.byname[c[0]])][0] if c else None

    def nombre_domain(self, texto, cutoff=0.7):
        noms = {v[0].lower(): v[0] for v in self.TH.values()}
        t = texto.strip().lower()
        if not t.endswith("domain"):
            t += " domain"
        c = difflib.get_close_matches(t, noms.keys(), 1, cutoff)
        return noms[c[0]] if c else None

    def nombre_parte(self, texto):
        # quita prefijos/sufijos de rareza ("Sturdy Super HAND of ...")
        palabras = [w for w in re.split(r"\s+", texto.strip()) if w.lower() not in self.rare_words and w.lower() != "of"]
        for n in range(len(palabras), 0, -1):
            for i in range(0, len(palabras) - n + 1):
                r = self.nombre_obj(" ".join(palabras[i:i + n]), 0.8)
                if r:
                    return r
        return self.nombre_obj(texto, 0.6)

    def es_parte(self, nombre):
        iid = self.byname.get(nombre.lower())
        return iid is not None and any(r["kind"] == 2 and r["item"] == iid for r in self.L[:20000])

    def nombre_especie(self, texto):
        noms = {v.lower(): v for v in self.SP.values()}
        t = texto.strip().lower()
        if t in noms:
            return noms[t]
        c = difflib.get_close_matches(t, noms.keys(), 1, 0.8)
        if not c:   # el OCR puede pegar palabras delante ("Wild Renamon"): probar la última palabra
            c = difflib.get_close_matches(t.split()[-1], noms.keys(), 1, 0.8) if t.split() else []
        return noms[c[0]] if c else None

    def nombre_mod(self, texto):
        t = re.sub(r"[\d%+.,\-]+", " ", texto).strip().lower()
        c = difflib.get_close_matches(t, self.mod_por_nombre.keys(), 1, 0.85)
        return self.mod_por_nombre[c[0]] if c else None

    def tier_de(self, mod_id, valor):
        for T, (lo, hi) in sorted(self.mod_rangos.get(mod_id, {}).items()):
            if lo <= valor <= hi:
                return T
        return None

    # ---------- precios ----------
    def precio_objeto(self, nombre):
        if nombre in self.tasa:
            return self.tasa[nombre], tr("f_tasa")
        iid = self.byname.get(nombre.lower())
        if iid is None:
            return None, tr("f_no_existe")
        v = [(self.en_car(r["price_item"], r["median"]), r["sales"]) for r in self.S
             if r["kind"] == 3 and r["item"] == iid and self.en_car(r["price_item"], 1)]
        if v:
            return _wmed(v), tr("f_ventas", n=sum(w for _, w in v))
        return None, tr("f_sin_ventas")

    def precio_domain(self, nombre, lv, rareza, glitched):
        th = [int(k) for k, v in self.TH.items() if v[0].lower() == nombre.lower()]
        if not th:
            return None, tr("f_dom_desc")
        iid = th[0] + 1023
        rar = RAREZA.get((rareza or "").lower())
        cand = [self.en_car(r["price_item"], r["price_count"]) / max(1, r["count"]) for r in self.L
                if r["kind"] == 1 and r["item"] == iid and bool(r["glitched"]) == bool(glitched)
                and (rar is None or r["rarity"] == rar) and r["level"] is not None and lv is not None
                and abs(r["level"] - lv) <= 5 and self.en_car(r["price_item"], 1)]
        if cand:
            cand.sort()
            return statistics.median(cand[:5]), tr("f_parecidas", n=len(cand))
        return None, tr("f_sin_parecidas")

    def precio_parte(self, nombre, mods):
        """mods: lista de (mod_id, tier o None). Usa publicaciones con el mismo mod top."""
        iid = self.byname.get((nombre or "").lower())
        mejores = [(m, T) for m, T in mods if self.mod_nombre.get(m) in MODS_TOP | MODS_T12]
        if not mejores:
            return None, tr("f_sin_mods")
        res = []
        for m, T in mejores:
            cand = []
            for r in self.L:
                if r["kind"] != 2 or not self.en_car(r["price_item"], 1):
                    continue
                a, tiers = r.get("affixes") or [], r.get("tiers") or []
                for i in range(len(a) // 2):
                    if a[2 * i] == m and (T is None or (i < len(tiers) and 5 - tiers[i] == T)):
                        cand.append((self.en_car(r["price_item"], r["price_count"]) / max(1, r["count"]),
                                     r["item"] == iid))
            if cand:
                mismos = sorted(p for p, s in cand if s)
                usar = mismos if len(mismos) >= 3 else sorted(p for p, _ in cand)
                res.append((statistics.median(usar[:5]), m, T, len(usar)))
        if not res:
            return None, tr("f_sin_mod")
        p, m, T, n = max(res)
        return p, tr("f_con_mod", n=n, mod=self.mod_nombre[m] + (f" T{T}" if T else ""))

    # ---------- Digimon ----------
    def precio_digimon(self, d):
        """d: dict de digimon.parsear (species, stage, quality). Publicaciones parecidas -> (car, fuente)."""
        sp_id = next((int(k) for k, v in self.SP.items() if v.lower() == (d.get("species") or "").lower()), None)
        stages = [s.lower() for s in self.stages]
        st = stages.index(d["stage"].lower()) if (d.get("stage") or "").lower() in stages else None
        q = d.get("quality")
        tier = None if q is None else 3 if q >= 95 else 2 if q >= 85 else 1 if q >= 60 else 0
        D = [r for r in self.L if r["kind"] == 4 and self.en_car(r["price_item"], 1)
             and (tier is None or r["qtier"] == tier)]
        precio = lambda r: self.en_car(r["price_item"], r["price_count"]) / max(1, r["count"])
        def pide(filtro, tol):
            c = sorted(precio(r) for r in D if filtro(r) and (q is None or (r["qpts"] is not None
                                                                         and abs(r["qpts"] - q) <= tol)))
            return c
        intentos = [
            (lambda r: r["species"] == sp_id and (st is None or r["stage"] == st), 3, "f_dg_igual"),
            (lambda r: r["species"] == sp_id and (st is None or r["stage"] == st), 8, "f_dg_parecida"),
            (lambda r: st is not None and r["stage"] == st, 3, "f_dg_etapa"),
        ]
        if q is None:
            c = sorted(precio(r) for r in D if r["species"] == sp_id and (st is None or r["stage"] == st))
            if c:
                return statistics.median(c[:5]), tr("f_dg_sin_q", n=len(c)), False
            return None, tr("f_sin_parecidas"), True
        for f, tol, clave in intentos:
            c = pide(f, tol)
            if len(c) >= 3:
                return statistics.median(c[:5]), tr(clave, n=len(c)), True
        c = pide(intentos[0][0], 100)
        if c:
            return statistics.median(c[:5]), tr("f_dg_poco", n=len(c)), False
        return None, tr("f_sin_parecidas"), True

    # ---------- reglas del usuario ----------
    def regla(self, e):
        """Devuelve None si el item se valora, o el motivo para ignorarlo."""
        tipo, nombre = e.get("tipo"), e.get("nombre") or ""
        if tipo == "digimon":
            return None
        if tipo == "domain":
            return None if e.get("glitched") else tr("r_domain")
        if tipo == "parte":
            if e.get("salvageada"):
                return tr("r_salvage")
            if e.get("glitched"):
                return None
            mods = e.get("mods")
            if mods is None:
                return tr("r_selecciona") if (e.get("rareza") or "").lower() == "rare" else tr("r_sin_mods")
            for m, T in mods:
                n = self.mod_nombre.get(m)
                if n in MODS_TOP or (n in MODS_T12 and T in (1, 2)):
                    return None
            return tr("r_sin_mods")
        if "disk" in nombre.lower():
            return tr("r_disk")
        if nombre in self.tasa:
            return None
        iid = self.byname.get(nombre.lower())
        v = self.ventas_item.get((3, iid), 0) if iid is not None else 0
        if v < MIN_VENTAS:
            return tr("r_rotacion", v=v)
        return None

    def valorar(self, loot):
        filas, ignorados, total = [], [], 0.0
        for e in loot:
            motivo = self.regla(e)
            if e.get("tipo") == "digimon":
                dd = e["datos"]
                etiqueta = " ".join(x for x in (dd.get("species"), dd.get("stage"),
                                                f"Lv. {dd['level']}" if dd.get("level") else None,
                                                f"Q{dd['quality']}" if dd.get("quality") is not None else "Q?") if x)
            else:
                etiqueta = e["nombre"] + (f" Lv. {e['lv']}" if e.get("lv") else "") + \
                    (f" {e['rareza']}" if e.get("rareza") else "") + (" Glitched" if e.get("glitched") else "")
            if motivo:
                ignorados.append({"item": etiqueta, "cant": e.get("cant", 1), "motivo": motivo})
                continue
            if e.get("tipo") == "digimon":
                p, src, _ = self.precio_digimon(e["datos"])
            elif e.get("tipo") == "domain":
                p, src = self.precio_domain(e["nombre"], e.get("lv"), e.get("rareza"), e.get("glitched"))
            elif e.get("tipo") == "parte":
                p, src = self.precio_parte(e["nombre"], e.get("mods") or [])
            else:
                p, src = self.precio_objeto(e["nombre"])
            q = e.get("cant", 1)
            v = p * q if p else None
            if v:
                total += v
            filas.append({"item": etiqueta, "cant": q, "car": round(v, 2) if v else None,
                          "plane": round(self.plane(v), 3) if v else None,
                          "texto": self.desglose(v) if v else tr("sin_precio"), "fuente": src})
        filas.sort(key=lambda f: -(f["car"] or 0))
        return {"filas": filas, "ignorados": ignorados, "car": round(total, 2),
                "plane": round(self.plane(total), 3), "texto": self.desglose(total)}
