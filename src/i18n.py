"""Textos en español e inglés. tr("clave", **datos) devuelve el texto en el idioma activo."""

IDIOMA = "es"

T = {
    # ventana
    "buscando": ("Buscando el juego…", "Looking for the game…"),
    "no_juego": ("Juego no encontrado", "Game not found"),
    "en_domain": ("En domain", "In domain"),
    "en_ciudad": ("En la ciudad", "In town"),
    "resumen": ("Run Summary", "Run Summary"),
    "ultima_ninguna": ("Última run: todavía ninguna", "Last run: none yet"),
    "ultima": ("Última run · {domain} Lv. {lv} · {floors} piso(s) · {battles} batalla(s)",
               "Last run · {domain} Lv. {lv} · {floors} floor(s) · {battles} battle(s)"),
    "nada_valor": ("Nada con valor de mercado", "Nothing with market value"),
    "ignorados": ("{n} ignorados: ", "{n} ignored: "),
    "selecciona": ("Selecciona en el resumen: {lista} para leer sus mods.",
                   "Select in the summary: {lista} to read its mods."),
    "no_reconoci": ("No reconocí: {lista}. Usa Corregir.", "Couldn't read: {lista}. Use Fix."),
    "sesion": ("Sesión: {n} runs · {plane:.2f} Plane · {ph:.1f} Plane/hora",
               "Session: {n} runs · {plane:.2f} Plane · {ph:.1f} Plane/hour"),
    "precios_hace": ("precios hace {m} min", "prices {m} min ago"),
    "historial": ("Historial", "History"),
    "corregir": ("Corregir", "Fix"),
    "menu": ("Menú", "Menu"),
    "m_entrada": ("Marcar entrada al domain (F8)", "Mark domain entry (F8)"),
    "m_reiniciar": ("Reiniciar sesión (empezar de cero)", "Reset session (start from zero)"),
    "m_ocultar": ("Ocultar ventanita (F9)", "Hide overlay (F9)"),
    "m_idioma": ("English", "Español"),
    "m_donar": ("Apoyar el proyecto ♥", "Support the project ♥"),
    "m_web": ("Página del proyecto / ayuda", "Project page / help"),
    "m_salir": ("Salir", "Quit"),
    "confirmar_reinicio": ("¿Empezar una sesión nueva? Los contadores de la sesión vuelven a cero.\n"
                           "Tu historial de runs NO se borra.",
                           "Start a new session? Session counters go back to zero.\n"
                           "Your run history is NOT deleted."),
    "nueva_version": ("Nueva versión {v} disponible", "New version {v} available"),
    "error_pantalla": ("Error leyendo la pantalla (ver tracker.log)", "Error reading the screen (see tracker.log)"),
    "error_precios": ("No pude descargar los precios de dw2o.cc: {e}", "Couldn't download prices from dw2o.cc: {e}"),
    # Digimon
    "dg_titulo": ("Digimon copiados: {n} · {plane:.2f} Plane", "Copied Digimon: {n} · {plane:.2f} Plane"),
    "dg_sumar": ("Sumar a la última run", "Add to last run"),
    "dg_mas": ("… y {n} más (ver digimon.jsonl)", "… and {n} more (see digimon.jsonl)"),
    "dg_poco": ("Precio poco fiable en {lista}: hay pocas publicaciones parecidas.",
                "Unreliable price for {lista}: few similar listings."),
    "sin_precio": ("sin precio", "no price"),
    # corregir
    "c_titulo": ("Corregir la última run", "Fix the last run"),
    "c_ayuda": ("Una línea por ítem. Formatos:\n"
                "  2 x Binary Shard\n"
                "  parte: Super HAND Lv 42 Rare | Toy find T2, EXP T4\n"
                "  domain: Patch Domain Lv 41 Basic glitched\n"
                "Domain y tiempo (min:seg) en la primera línea:  run: SCSI Domain Lv 40 | 6:42",
                "One line per item. Formats:\n"
                "  2 x Binary Shard\n"
                "  part: Super HAND Lv 42 Rare | Toy find T2, EXP T4\n"
                "  domain: Patch Domain Lv 41 Basic glitched\n"
                "Domain and time (min:sec) on the first line:  run: SCSI Domain Lv 40 | 6:42"),
    "c_guardar": ("Guardar", "Save"),
    "c_error": ("No entendí esta línea: {e}", "Couldn't understand this line: {e}"),
    # motivos para ignorar
    "r_domain": ("domain no Glitched", "domain not Glitched"),
    "r_disk": ("Disk", "Disk"),
    "r_salvage": ("parte salvageada", "salvaged part"),
    "r_selecciona": ("parte: selecciónala para leer sus mods", "part: select it to read its mods"),
    "r_sin_mods": ("parte sin mods buenos", "part without good mods"),
    "r_rotacion": ("poca rotación ({v} ventas en 14 d)", "low turnover ({v} sales in 14 d)"),
    # fuentes de precio
    "f_tasa": ("tasa de cambio", "exchange rate"),
    "f_ventas": ("mediana de {n} ventas (14 d)", "median of {n} sales (14 d)"),
    "f_sin_ventas": ("sin ventas", "no sales"),
    "f_no_existe": ("no existe", "unknown item"),
    "f_parecidas": ("{n} publicaciones parecidas", "{n} similar listings"),
    "f_sin_parecidas": ("sin publicaciones parecidas", "no similar listings"),
    "f_dom_desc": ("domain desconocido", "unknown domain"),
    "f_sin_mods": ("sin mods valiosos", "no valuable mods"),
    "f_con_mod": ("{n} publicaciones con {mod}", "{n} listings with {mod}"),
    "f_sin_mod": ("sin publicaciones con esos mods", "no listings with those mods"),
    "f_dg_igual": ("{n} publicaciones: misma especie y calidad", "{n} listings: same species and quality"),
    "f_dg_parecida": ("{n} publicaciones: misma especie, calidad parecida",
                      "{n} listings: same species, similar quality"),
    "f_dg_etapa": ("{n} publicaciones: misma etapa y calidad (otras especies)",
                   "{n} listings: same stage and quality (other species)"),
    "f_dg_poco": ("{n} publicaciones de la especie (calidad distinta, poco fiable)",
                  "{n} listings of the species (different quality, unreliable)"),
    "f_dg_sin_q": ("{n} publicaciones de la especie (calidad aún desconocida)",
                   "{n} listings of the species (quality not known yet)"),
    "cap_titulo": ("Capturados en esta run: {n}", "Captured this run: {n}"),
    "cap_copiar": ("Copia tus Digimon en el juego para ver su calidad y precio exacto.",
                   "Copy your Digimon in game to see their exact quality and price."),
    "menos_car": ("< 1 Car", "< 1 Car"),
}


def set_lang(lang):
    global IDIOMA
    IDIOMA = "en" if lang == "en" else "es"


def tr(clave, **datos):
    par = T.get(clave)
    if not par:
        return clave
    txt = par[1] if IDIOMA == "en" else par[0]
    return txt.format(**datos) if datos else txt
