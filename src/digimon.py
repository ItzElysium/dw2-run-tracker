"""Lee el texto que exporta el juego al copiar Digimon ("DW2 Online Digimon export v1")."""
import re

CABECERA = "DW2 Online Digimon export v1"


def es_export(texto):
    return bool(texto) and texto.lstrip().startswith(CABECERA)


def parsear(texto):
    """Devuelve una lista de Digimon: dicts con name, species, stage, level, quality, place, skills..."""
    cuerpo = texto.split(CABECERA, 1)[1]
    bloques = [b for b in re.split(r"\n\s*\n", cuerpo) if b.strip()]
    out = []
    for b in bloques:
        d = {}
        for linea in b.splitlines():
            if ":" not in linea:
                continue
            k, v = linea.split(":", 1)
            k, v = k.strip().lower(), v.strip()
            if k in ("level", "max level", "dp", "attack", "defense", "speed", "quality", "limit break"):
                m = re.search(r"-?\d+", v)
                d[k.replace(" ", "_")] = int(m.group()) if m else None
            elif k in ("name", "species", "place", "stage", "type", "specialty"):
                d[k] = v
            elif k == "skills":
                d["skills"] = v
        if d.get("species"):
            out.append(d)
    return out


def calidad(q):
    if q is None:
        return None
    return "Perfect" if q >= 95 else "Rare" if q >= 85 else "Fine" if q >= 60 else "Normal"
