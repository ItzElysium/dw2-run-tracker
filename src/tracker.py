"""DW2 Run Tracker: mide cada domain run de DW2 Online, lee el Run Summary y valora el loot en toys.

Solo mira la ventana del juego (capturas de pantalla). No lee memoria, no toca archivos del juego
y no envía nada al juego.

Teclas (funcionan con el juego en primer plano):
  F8  marcar "entré al domain" (respaldo si la detección automática no vio el cuadro del piso)
  F9  mostrar / ocultar la ventanita
"""
import ctypes, ctypes.wintypes as wt, json, logging, os, queue, re, sys, threading, time, traceback, webbrowser
import urllib.request
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageGrab, ImageDraw

if sys.stdout is None:                      # sin consola (pythonw / .exe): evita fallos de librerías que escriben
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

VERSION = "1.1.0"
REPO = "ItzElysium/dw2-run-tracker"           # repositorio de GitHub (avisos de nueva versión)
WEB = f"https://github.com/{REPO}"
DONAR_URL = ""                                # enlace de donaciones (vacío = no se muestra)

AQUI = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
if getattr(sys, "frozen", False):            # instalado: los datos van a %LOCALAPPDATA%\DW2RunTracker
    DATOS = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "DW2RunTracker")
else:
    DATOS = os.path.join(AQUI, "datos")
CAPT = os.path.join(DATOS, "capturas")
RUNS = os.path.join(DATOS, "runs.jsonl")
CONFIG = os.path.join(DATOS, "config.json")
HISTORIAL = os.path.join(DATOS, "historial.html")
SPRITES = os.path.join(DATOS, "sprites")      # miniaturas recortadas de tu propia pantalla (solo en tu PC)
os.makedirs(CAPT, exist_ok=True)
os.makedirs(SPRITES, exist_ok=True)
logging.basicConfig(filename=os.path.join(DATOS, "tracker.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
sys.path.insert(0, AQUI)
import i18n                          # noqa: E402
from i18n import tr                  # noqa: E402
from precios import Mercado          # noqa: E402
import lector                        # noqa: E402
import historial                     # noqa: E402
import digimon                       # noqa: E402

TITULO_JUEGO = "DW2 Online"
INTERVALO = 1.0          # segundos entre revisiones de la ventana
user32 = ctypes.windll.user32 if os.name == "nt" else None
if user32:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)     # coordenadas reales en pantallas con zoom
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


# ---------------------------------------------------------------- utilidades
def ventana_juego():
    """Rectángulo (x0, y0, x1, y1) del área de juego en pantalla, o None."""
    hwnd = user32.FindWindowW(None, TITULO_JUEGO)
    if not hwnd or user32.IsIconic(hwnd):
        return None
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    if r.right < 200 or r.bottom < 200:
        return None
    return (p.x, p.y, p.x + r.right, p.y + r.bottom)


def capturar(rect):
    return ImageGrab.grab(bbox=rect, all_screens=True).convert("RGB")


def dur(s):
    if s is None:
        return "—"
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def cargar_json(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return defecto


def guardar_json(ruta, data):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, ruta)


def idioma_windows():
    try:
        return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0A else "en"
    except Exception:
        return "es"


def cargar_runs():
    out = []
    if os.path.exists(RUNS):
        with open(RUNS, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except Exception:
                        pass
    return out


def guardar_runs(runs):
    tmp = RUNS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in runs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, RUNS)


def version_tupla(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


# ---------------------------------------------------------------- trabajo en segundo plano
class Vigilante(threading.Thread):
    """Revisa la ventana del juego, detecta entrada al domain y el Run Summary."""

    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self.mercado = app.mercado
        self.cmd = queue.Queue()
        self.reiniciar()

    def reiniciar(self):
        self.estado = "ciudad"            # ciudad | domain | resumen
        self.inicio = None                # cuándo empezó la run actual
        self.inicio_fuente = None         # "auto" | "F8" | "aprox"
        self.cierre_resumen = None
        self.ausente = 0
        self.ultimo_panel = 0
        self.run_actual = None
        self.geo = None
        self.piso_max = None
        self.capturas = []                # Digimon que se unieron durante la run actual
        self.ult_captura = {}

    def marcar_entrada(self, fuente="F8"):
        self.cmd.put(("entrada", fuente))

    def pedir_reinicio(self):
        self.cmd.put(("reiniciar", None))

    def run(self):
        while True:
            try:
                while not self.cmd.empty():
                    c, arg = self.cmd.get_nowait()
                    if c == "entrada" and self.estado != "resumen":
                        self.estado, self.inicio, self.inicio_fuente = "domain", time.time(), arg
                        self.app.evento("estado", {"estado": "domain", "inicio": self.inicio, "fuente": arg})
                    elif c == "reiniciar":
                        self.reiniciar()
                        self.app.evento("estado", {"estado": "ciudad"})
                self.ciclo()
            except Exception:
                logging.error(traceback.format_exc())
                self.app.evento("error", tr("error_pantalla"))
                time.sleep(3)
            time.sleep(0.2 if self.estado == "domain" else INTERVALO)

    def ciclo(self):
        rect = ventana_juego()
        if not rect:
            self.app.evento("juego", False)
            time.sleep(2)
            return
        self.app.evento("juego", True)
        img = capturar(rect)
        W, H = img.size
        ov = getattr(self.app, "overlay_rect", None)          # tapar la ventanita del tracker
        if ov:
            ImageDraw.Draw(img).rectangle((ov[0] - rect[0], ov[1] - rect[1], ov[2] - rect[0], ov[3] - rect[1]),
                                          fill=(0, 0, 0))
        if time.time() - getattr(self, "ultimo_diag", 0) > 60:
            self.ultimo_diag = time.time()
            logging.info(f"ventana {rect} captura {img.size} estado {self.estado} "
                         f"lectura avisos {getattr(self, 't_aviso', 0):.1f}s")
        self.vuelta = getattr(self, "vuelta", 0) + 1
        if self.estado == "domain":
            t0 = time.time()
            self.buscar_capturas(img)      # avisos de Digimon que se unen (cada vuelta)
            self.t_aviso = time.time() - t0
            if self.vuelta % 2:
                return                     # el título del resumen y el piso, en vueltas alternas
        # revisión rápida: el título "Run Summary" está en la franja superior central
        franja = img.crop((int(W * 0.15), 0, int(W * 0.55), int(H * 0.25)))
        if franja.width > 500:
            franja = franja.resize((500, max(1, int(franja.height * 500 / franja.width))))
        rapido = lector.leer(franja)
        if lector.es_resumen(rapido):
            self.ausente = 0
            if self.estado != "resumen":
                self.nuevo_resumen(img)
            elif self.run_actual and time.time() - self.ultimo_panel > 2:
                self.releer_resumen(img)
            return
        if self.estado == "resumen":
            self.ausente += 1
            if self.ausente >= 2:
                self.estado, self.cierre_resumen = "ciudad", time.time()
                self.run_actual = None
                self.app.evento("estado", {"estado": "ciudad"})
            return
        hud = lector.piso_hud(img)
        if not hud and self.estado == "ciudad" and self.vuelta % 3 == 0:
            self.buscar_sprites(img)       # mercado de Digimon abierto: guarda miniaturas nuevas
        if hud:
            tema, piso = hud
            if self.estado == "ciudad":
                self.estado, self.inicio, self.inicio_fuente = "domain", time.time(), "auto"
                self.piso_max = piso
                self.app.evento("estado", {"estado": "domain", "inicio": self.inicio, "fuente": "auto",
                                           "tema": tema, "piso": piso})
            elif self.estado == "domain" and piso != self.piso_max:
                self.piso_max = max(piso, self.piso_max or piso)
                self.app.evento("estado", {"estado": "domain", "inicio": self.inicio,
                                           "fuente": self.inicio_fuente, "tema": tema, "piso": piso})

    def buscar_sprites(self, img):
        esc = img if img.width <= 1600 else img.resize((1600, int(img.height * 1600 / img.width)))
        textos = lector.leer(esc)
        if not any(re.search(r"DN[AÑ]", u[4]) for u in textos):
            return                         # no hay tarjetas de Digimon en pantalla
        nuevos = []
        for sp, im in lector.sprites_mercado(esc, textos, self.mercado):
            ruta = os.path.join(SPRITES, re.sub(r"[^A-Za-z0-9_-]", "_", sp) + ".png")
            if not os.path.exists(ruta):
                im.save(ruta)
                nuevos.append(sp)
        if nuevos:
            logging.info(f"miniaturas nuevas: {nuevos}")
            self.app.evento("sprites", nuevos)

    def buscar_capturas(self, img):
        """Avisos de captura en batalla: "It wants to join your party" y "was sent to Storage."."""
        confirmados, ofertas, niveles, pistas = lector.capturas_en_pantalla(img, self.mercado)
        ahora = time.time()
        self.niveles = getattr(self, "niveles", {})
        self.niveles.update(niveles)
        self.ofertas = getattr(self, "ofertas", {})
        for sp in ofertas:
            if sp not in self.ofertas:
                logging.info(f"quiere unirse: {sp}")
            self.ofertas.setdefault(sp, ahora)
        for sp in confirmados:
            self.ofertas.pop(sp, None)
            self.agregar_captura(sp)
        for sp, t0 in list(self.ofertas.items()):    # quiso unirse y no vimos la confirmación: se cuenta igual
            if ahora - t0 > 25:
                self.ofertas.pop(sp)
                self.agregar_captura(sp)
        if pistas and not confirmados and not ofertas and ahora - getattr(self, "ult_pista", 0) > 10:
            self.ult_pista = ahora
            logging.info(f"posible aviso de captura no reconocido: {pistas}")

    def agregar_captura(self, sp):
        if time.time() - self.ult_captura.get(sp, 0) < 20:
            return                         # el mismo aviso sigue en pantalla
        self.ult_captura[sp] = time.time()
        lv = getattr(self, "niveles", {}).get(sp)
        self.capturas.append({"species": sp, "level": lv, "quality": None, "stage": None})
        logging.info(f"captura detectada: {sp} Lv {lv}")
        self.app.evento("capturas", list(self.capturas))

    def nuevo_resumen(self, img):
        textos = lector.leer(img)
        run = lector.parsear(img, textos, self.mercado)
        if not run:
            return
        self.estado = "resumen"
        self.geo = run.pop("_geo")
        ahora = time.time()
        if self.inicio:
            duracion, fuente = ahora - self.inicio, self.inicio_fuente
        elif self.cierre_resumen:
            duracion, fuente = ahora - self.cierre_resumen, "aprox"     # desde el resumen anterior
        else:
            duracion, fuente = None, None
        self.inicio = None
        for d in self.capturas:          # los Digimon capturados cuentan en la run
            run["loot"].append({"tipo": "digimon", "nombre": d["species"], "datos": dict(d), "capturado": True})
        self.capturas, self.ult_captura, self.ofertas, self.niveles = [], {}, {}, {}
        run.update({"id": datetime.now().strftime("%Y%m%d-%H%M%S"), "fin": ahora,
                    "duracion": round(duracion) if duracion else None, "duracion_fuente": fuente,
                    "version": VERSION})
        try:
            nombre = os.path.join(CAPT, run["id"] + ".jpg")
            img.save(nombre, quality=80)
            run["captura"] = os.path.relpath(nombre, DATOS)
        except Exception:
            pass
        self.mercado.actualizar_si_toca()
        run["valor"] = self.mercado.valorar(run["loot"])
        self.run_actual = run
        self.app.evento("run", run)
        self.revisar_panel(img, textos)

    def releer_resumen(self, img):
        """El resumen sigue abierto: junta ítems nuevos (lista desplazada) y lee mods de la parte seleccionada."""
        self.ultimo_panel = time.time()
        textos = lector.leer(img)
        nueva = lector.parsear(img, textos, self.mercado)
        if not nueva:
            return
        geo = nueva.pop("_geo")
        if lector.mezclar(self.run_actual, nueva):
            self.run_actual["valor"] = self.mercado.valorar(self.run_actual["loot"])
            self.app.evento("run", self.run_actual)
        self.geo = geo
        self.revisar_panel(img, textos)

    def revisar_panel(self, img, textos=None):
        """Si hay partes sin mods leídos, mira el panel derecho (ítem seleccionado)."""
        self.ultimo_panel = time.time()
        run = self.run_actual
        pend = [e for e in run["loot"] if e.get("tipo") == "parte" and e.get("mods") is None
                and not e.get("salvageada")]
        if not pend or not self.geo:
            return
        if textos is None:
            x0 = int(self.geo["corte"])
            zona = img.crop((x0, 0, img.width, img.height))
            textos = [(a + x0, b, c + x0, d, t, p) for a, b, c, d, t, p in lector.leer(zona)]
        r = lector.leer_panel_parte(textos, self.geo, self.mercado)
        if not r:
            return
        nombre, mods = r
        for e in pend:
            if e["nombre"].lower() == nombre.lower():
                e["mods"] = mods
                run["valor"] = self.mercado.valorar(run["loot"])
                self.app.evento("run", run)
                break


class Teclas(threading.Thread):
    """F8 y F9 globales (funcionan con el juego en primer plano)."""

    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app

    def run(self):
        ok8 = user32.RegisterHotKey(None, 1, 0x4000, 0x77)     # F8, MOD_NOREPEAT
        ok9 = user32.RegisterHotKey(None, 2, 0x4000, 0x78)     # F9
        if not (ok8 and ok9):
            logging.warning("No pude registrar F8/F9 (¿otro programa las usa?)")
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message == 0x0312:                              # WM_HOTKEY
                self.app.evento("tecla", msg.wParam)


def buscar_version(app):
    """Consulta GitHub una vez al iniciar por si hay una versión nueva."""
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                     headers={"User-Agent": f"DW2RunTracker/{VERSION}"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.load(r)
        tag = data.get("tag_name", "")
        if tag and version_tupla(tag) > version_tupla(VERSION):
            app.evento("version", (tag, data.get("html_url") or WEB))
    except Exception:
        pass


# ---------------------------------------------------------------- interfaz
FONDO, PANEL, BORDE, TEXTO, GRIS = "#0D1814", "#132620", "#2A4A3C", "#E6F0EA", "#9DB5A8"
ORO, VERDE, ROJO, AVISO = "#F2C94C", "#4FD1A5", "#F28B82", "#F2B35A"
ANCHO = 360


class App:
    def __init__(self):
        self.q = queue.Queue()
        self.cfg = cargar_json(CONFIG, {})
        i18n.set_lang(self.cfg.get("idioma") or idioma_windows())
        self.root = tk.Tk()
        self.root.withdraw()
        try:
            self.mercado = Mercado(DATOS)
        except Exception as e:
            messagebox.showerror("DW2 Run Tracker", str(e))
            raise SystemExit
        self.runs = cargar_runs()
        self.sesion_inicio = time.time()
        self.sesion = []                       # ids de runs de esta sesión
        self.ultima = None
        self.estado = {"estado": "ciudad"}
        self.juego = False
        self.overlay_rect = None
        self.nueva_version = None
        self.dg_actual = []
        self._mini = {}                        # caché de miniaturas para Tk
        self.capturas_vivo = []
        self.clip_ultimo = None
        self.construir()
        self.vig = Vigilante(self)
        self.vig.start()
        Teclas(self).start()
        threading.Thread(target=buscar_version, args=(self,), daemon=True).start()
        self.root.after(200, self.bomba)
        self.root.after(1000, self.reloj)
        self.generar_historial()

    def evento(self, tipo, dato):
        self.q.put((tipo, dato))

    # ----- ventana flotante
    def construir(self):
        viejo = getattr(self, "win", None)
        pos = None
        if viejo is not None:
            pos = (viejo.winfo_x(), viejo.winfo_y())
            viejo.destroy()
        w = self.win = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.attributes("-alpha", 0.93)
        w.configure(bg=FONDO, highlightbackground=BORDE, highlightthickness=1)
        if pos is None:
            sw = w.winfo_screenwidth()
            pos = (self.cfg.get("x", sw - ANCHO - 40), self.cfg.get("y", 80))
        w.geometry(f"{ANCHO}x10+{pos[0]}+{pos[1]}")
        f = ("Segoe UI", 10)

        # cabecera: se arrastra desde cualquier parte salvo los botones
        top = tk.Frame(w, bg=PANEL)
        top.pack(fill="x")
        self.punto = tk.Label(top, text="●", fg=GRIS, bg=PANEL, font=("Segoe UI", 9))
        self.punto.pack(side="left", padx=(12, 4), pady=8)
        titulo = tk.Label(top, text="DW2 Run Tracker", fg=TEXTO, bg=PANEL, font=("Segoe UI Semibold", 10))
        titulo.pack(side="left")
        cerrar = tk.Label(top, text="✕", fg=GRIS, bg=PANEL, font=f, cursor="hand2")
        cerrar.pack(side="right", padx=(4, 10))
        cerrar.bind("<Button-1>", lambda e: self.salir())
        menu = tk.Label(top, text="☰", fg=TEXTO, bg=PANEL, font=("Segoe UI", 11), cursor="hand2")
        menu.pack(side="right", padx=4)
        menu.bind("<Button-1>", self.abrir_menu)
        self.lbl_estado = tk.Label(top, text=tr("buscando"), fg=GRIS, bg=PANEL, font=("Consolas", 9))
        self.lbl_estado.pack(side="right", padx=4)
        for wd in (top, self.punto, titulo, self.lbl_estado):
            wd.bind("<ButtonPress-1>", self._ini_mover)
            wd.bind("<B1-Motion>", self._mover)
            wd.bind("<ButtonRelease-1>", self._fin_mover)
            wd.configure(cursor="fleur")

        cuerpo = tk.Frame(w, bg=FONDO)
        cuerpo.pack(fill="both", expand=True, padx=14, pady=10)
        self.lbl_run = tk.Label(cuerpo, text=tr("ultima_ninguna"), fg=GRIS, bg=FONDO, font=("Segoe UI", 9),
                                anchor="w", justify="left", wraplength=ANCHO - 30)
        self.lbl_run.pack(fill="x")
        fila = tk.Frame(cuerpo, bg=FONDO)
        fila.pack(fill="x", pady=(4, 2))
        self.lbl_valor = tk.Label(fila, text="—", fg=ORO, bg=FONDO, font=("Consolas", 26, "bold"))
        self.lbl_valor.pack(side="left")
        self.lbl_tiempo = tk.Label(fila, text="", fg=TEXTO, bg=FONDO, font=("Consolas", 15, "bold"))
        self.lbl_tiempo.pack(side="right")
        self.lbl_desg = tk.Label(cuerpo, text="", fg="#C9D8CF", bg=FONDO, font=f, anchor="w")
        self.lbl_desg.pack(fill="x")
        self.lista = tk.Frame(cuerpo, bg=FONDO, highlightbackground=BORDE, highlightthickness=1)
        self.lista.pack(fill="x", pady=8)
        self.lbl_ign = tk.Label(cuerpo, text="", fg=GRIS, bg=FONDO, font=("Segoe UI", 8), anchor="w",
                                justify="left", wraplength=ANCHO - 30)
        self.lbl_ign.pack(fill="x")
        self.lbl_aviso = tk.Label(cuerpo, text="", fg="#F6DDB5", bg="#3A2A12", font=("Segoe UI", 9), anchor="w",
                                  justify="left", wraplength=ANCHO - 40, padx=8, pady=6)

        self.dg = tk.Frame(w, bg=FONDO)          # Digimon copiados desde el juego
        self.dg_lbl = tk.Label(self.dg, text="", fg=TEXTO, bg=FONDO, font=("Segoe UI Semibold", 9), anchor="w")
        self.dg_lbl.pack(fill="x")
        self.dg_lista = tk.Frame(self.dg, bg=FONDO, highlightbackground=BORDE, highlightthickness=1)
        self.dg_lista.pack(fill="x", pady=4)
        self.dg_btn = tk.Label(self.dg, text=tr("dg_sumar"), fg=VERDE, bg=FONDO,
                               font=("Segoe UI", 9, "underline"), cursor="hand2")
        self.dg_btn.pack(anchor="w")
        self.dg_btn.bind("<Button-1>", lambda e: self.sumar_digimon())

        self.pie = tk.Frame(w, bg=PANEL)
        self.pie.pack(fill="x", side="bottom")
        self.lbl_sesion = tk.Label(self.pie, text=tr("sesion", n=0, plane=0, ph=0), fg=TEXTO, bg=PANEL,
                                   font=("Consolas", 10), anchor="w", justify="left")
        self.lbl_sesion.pack(fill="x", padx=14, pady=(8, 2))
        bot = tk.Frame(self.pie, bg=PANEL)
        bot.pack(fill="x", padx=10, pady=(2, 8))
        for txt, fn in ((tr("historial"), self.abrir_historial), (tr("corregir"), self.corregir)):
            b = tk.Label(bot, text=txt, fg=VERDE, bg=PANEL, font=("Segoe UI", 9, "underline"), cursor="hand2")
            b.pack(side="left", padx=4)
            b.bind("<Button-1>", lambda e, fn=fn: fn())
        self.lbl_precios = tk.Label(bot, text="", fg=GRIS, bg=PANEL, font=("Segoe UI", 8))
        self.lbl_precios.pack(side="right", padx=4)
        self.lbl_version = tk.Label(self.pie, text="", fg=AVISO, bg=PANEL, font=("Segoe UI", 8, "underline"),
                                    cursor="hand2", anchor="w")
        self.lbl_version.bind("<Button-1>", lambda e: self.nueva_version and webbrowser.open(self.nueva_version[1]))
        if self.nueva_version:
            self.mostrar_version()
        if self.ultima:
            self.pintar_run(self.ultima)
            self.pintar_sesion()
        if self.dg_actual or self.capturas_vivo:
            self.pintar_digimon()
        self.ajustar()

    def _ini_mover(self, e):
        self._dx, self._dy = e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y()

    def _mover(self, e):
        if hasattr(self, "_dx"):
            self.win.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _fin_mover(self, e):
        self.cfg["x"], self.cfg["y"] = self.win.winfo_x(), self.win.winfo_y()
        self.guardar_cfg()

    def ajustar(self):
        self.win.update_idletasks()
        self.win.geometry(f"{ANCHO}x{self.win.winfo_reqheight()}")

    def guardar_cfg(self):
        try:
            guardar_json(CONFIG, self.cfg)
        except Exception:
            logging.error(traceback.format_exc())

    # ----- menú
    def abrir_menu(self, e):
        m = tk.Menu(self.root, tearoff=0, bg=PANEL, fg=TEXTO, activebackground=BORDE, activeforeground=TEXTO,
                    font=("Segoe UI", 9))
        m.add_command(label=tr("m_entrada"), command=lambda: self.vig.marcar_entrada("F8"))
        m.add_command(label=tr("m_reiniciar"), command=self.reiniciar_sesion)
        m.add_command(label=tr("m_ocultar"), command=self.alternar)
        m.add_separator()
        m.add_command(label=tr("m_idioma"), command=self.cambiar_idioma)
        m.add_command(label=tr("m_web"), command=lambda: webbrowser.open(WEB))
        if DONAR_URL:
            m.add_command(label=tr("m_donar"), command=lambda: webbrowser.open(DONAR_URL))
        m.add_separator()
        m.add_command(label=f"v{VERSION}", state="disabled")
        m.add_command(label=tr("m_salir"), command=self.salir)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def alternar(self):
        self.win.withdraw() if self.win.state() == "normal" else self.win.deiconify()

    def cambiar_idioma(self):
        nuevo = "es" if i18n.IDIOMA == "en" else "en"
        i18n.set_lang(nuevo)
        self.cfg["idioma"] = nuevo
        self.guardar_cfg()
        for r in self.runs:                     # vuelve a escribir los motivos y fuentes en el idioma nuevo
            try:
                r["valor"] = self.mercado.valorar(r["loot"])
            except Exception:
                pass
        if self.ultima:
            self.ultima = next((r for r in self.runs if r["id"] == self.ultima["id"]), self.ultima)
        self.construir()
        self.generar_historial()

    def reiniciar_sesion(self):
        if not messagebox.askyesno("DW2 Run Tracker", tr("confirmar_reinicio"), parent=self.win):
            return
        self.sesion, self.sesion_inicio, self.ultima = [], time.time(), None
        self.dg_actual, self.estado = [], {"estado": "ciudad"}
        self.vig.pedir_reinicio()
        self.construir()

    def salir(self):
        self.guardar_cfg()
        self.root.destroy()

    def mostrar_version(self):
        self.lbl_version.config(text=tr("nueva_version", v=self.nueva_version[0]))
        self.lbl_version.pack(fill="x", padx=14, pady=(0, 6))
        self.ajustar()

    # ----- bucle de eventos
    def bomba(self):
        try:
            while True:
                tipo, dato = self.q.get_nowait()
                if tipo == "run":
                    self.recibir_run(dato)
                elif tipo == "estado":
                    self.estado = dato
                elif tipo == "juego":
                    self.juego = dato
                elif tipo == "tecla":
                    if dato == 1:
                        self.vig.marcar_entrada("F8")
                    elif dato == 2:
                        self.alternar()
                elif tipo == "sprites":
                    self._mini = {}
                    if self.dg_actual or self.capturas_vivo:
                        self.pintar_digimon()
                elif tipo == "capturas":
                    self.capturas_vivo = dato
                    self.pintar_digimon()
                elif tipo == "version":
                    self.nueva_version = dato
                    self.mostrar_version()
                elif tipo == "error":
                    self.lbl_ign.config(text=dato)
        except queue.Empty:
            pass
        self.root.after(200, self.bomba)

    def reloj(self):
        try:
            if self.win.state() == "normal":
                x, y = self.win.winfo_rootx(), self.win.winfo_rooty()
                self.overlay_rect = (x - 4, y - 4, x + self.win.winfo_width() + 4, y + self.win.winfo_height() + 4)
            else:
                self.overlay_rect = None
        except Exception:
            self.overlay_rect = None
        if not self.juego:
            self.lbl_estado.config(text=tr("no_juego"))
            self.punto.config(fg=GRIS)
        elif self.vig.estado == "domain" and self.estado.get("inicio"):
            t = time.time() - self.estado["inicio"]
            piso = self.estado.get("piso")
            self.lbl_estado.config(text=f"{tr('en_domain')}{f' · {piso}F' if piso else ''} · {dur(t)}")
            self.punto.config(fg=VERDE)
        elif self.vig.estado == "resumen":
            self.lbl_estado.config(text=tr("resumen"))
            self.punto.config(fg=ORO)
        else:
            self.lbl_estado.config(text=tr("en_ciudad"))
            self.punto.config(fg=GRIS)
        self.revisar_portapapeles()
        if self.mercado.generado:
            self.lbl_precios.config(text=tr("precios_hace", m=int((time.time() - self.mercado.cargado_en) / 60)))
        self.root.after(1000, self.reloj)

    # ----- runs
    def recibir_run(self, run):
        nueva = not any(r["id"] == run["id"] for r in self.runs)
        if nueva and self.capturas_vivo:
            self.capturas_vivo = []
            if not self.dg_actual:
                self.dg.pack_forget()
        guardada = json.loads(json.dumps(run))
        if nueva:
            self.runs.append(guardada)
            self.sesion.append(run["id"])
        else:
            self.runs = [guardada if r["id"] == run["id"] else r for r in self.runs]
        guardar_runs(self.runs)
        self.ultima = guardada
        self.pintar_run(guardada)
        self.pintar_sesion()
        self.generar_historial()

    def pintar_run(self, run):
        v = run["valor"]
        d = run.get("duracion")
        aprox = "~" if run.get("duracion_fuente") == "aprox" else ""
        self.lbl_run.config(text=tr("ultima", domain=run.get("domain") or "?", lv=run.get("lv") or "?",
                                    floors=run.get("floors") or "?", battles=run.get("battles") or "?"))
        self.lbl_valor.config(text=f"{v['plane']:.2f} Plane")
        self.lbl_tiempo.config(text=(aprox + dur(d)) if d else "")
        self.lbl_desg.config(text=v["texto"])
        for c in self.lista.winfo_children():
            c.destroy()
        for fl in v["filas"]:
            fr = tk.Frame(self.lista, bg=FONDO)
            fr.pack(fill="x", padx=8, pady=2)
            nom = fl["item"] + (f" ×{fl['cant']}" if fl["cant"] > 1 else "")
            tk.Label(fr, text=nom, fg=TEXTO, bg=FONDO, font=("Segoe UI", 9), anchor="w").pack(side="left")
            tk.Label(fr, text=fl["texto"], fg=TEXTO if fl["car"] else GRIS, bg=FONDO,
                     font=("Consolas", 9)).pack(side="right")
        if not v["filas"]:
            tk.Label(self.lista, text=tr("nada_valor"), fg=GRIS, bg=FONDO,
                     font=("Segoe UI", 9)).pack(padx=8, pady=4, anchor="w")
        ign = v["ignorados"]
        self.lbl_ign.config(text=(tr("ignorados", n=len(ign)) + "; ".join(
            f"{i['item']} ({i['motivo']})" for i in ign[:6]) + ("…" if len(ign) > 6 else "")) if ign else "")
        pend = [e for e in run["loot"] if e.get("tipo") == "parte" and e.get("mods") is None
                and not e.get("salvageada")]
        dud = [e for e in run["loot"] if e.get("dudoso")]
        avisos = []
        if pend:
            avisos.append(tr("selecciona", lista=", ".join(e["nombre"] for e in pend)))
        if dud:
            avisos.append(tr("no_reconoci", lista=", ".join(e["leido"] for e in dud)))
        if avisos:
            self.lbl_aviso.config(text="\n".join(avisos))
            self.lbl_aviso.pack(fill="x", pady=(6, 0))
        else:
            self.lbl_aviso.pack_forget()
        self.ajustar()

    def pintar_sesion(self):
        rs = [r for r in self.runs if r["id"] in self.sesion]
        plane = self.mercado.plane(sum(r["valor"]["car"] for r in rs))
        inicio = self.sesion_inicio
        if rs and rs[0].get("duracion"):
            inicio = min(inicio, rs[0]["fin"] - rs[0]["duracion"])
        horas = max((time.time() - inicio) / 3600, 1 / 60)
        self.lbl_sesion.config(text=tr("sesion", n=len(rs), plane=plane, ph=plane / horas))

    def generar_historial(self):
        try:
            historial.generar(self.runs, self.mercado, HISTORIAL, i18n.IDIOMA)
        except Exception:
            logging.error(traceback.format_exc())

    def abrir_historial(self):
        self.generar_historial()
        webbrowser.open("file:///" + HISTORIAL.replace("\\", "/"))

    # ----- Digimon copiados en el juego
    def revisar_portapapeles(self):
        try:
            txt = self.root.clipboard_get()
        except Exception:
            return
        if not digimon.es_export(txt) or txt == self.clip_ultimo:
            return
        self.clip_ultimo = txt
        lista = digimon.parsear(txt)
        if not lista:
            return
        self.mercado.actualizar_si_toca()
        filas = []
        for d in lista:
            p, src, fiable = self.mercado.precio_digimon(d)
            filas.append({"datos": d, "car": p, "fuente": src, "fiable": fiable})
        filas.sort(key=lambda f: -(f["car"] or 0))
        self.completar_capturados(lista)
        self.dg_actual = filas
        try:
            with open(os.path.join(DATOS, "digimon.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"fecha": time.time(), "digimon": filas}, ensure_ascii=False) + "\n")
        except Exception:
            logging.error(traceback.format_exc())
        self.pintar_digimon()

    def completar_capturados(self, lista):
        """Si copiaste Digimon que se capturaron en la última run, les pone su calidad real."""
        run = self.ultima
        if not run:
            return
        pend = [e for e in run["loot"] if e.get("capturado") and e["datos"].get("quality") is None]
        cambio = False
        for e in pend:
            d0 = e["datos"]
            cand = [d for d in lista if (d.get("species") or "").lower() == d0["species"].lower()
                    and (d0.get("level") is None or d.get("level") == d0["level"])]
            if cand:
                e["datos"] = dict(cand[0])
                lista = [d for d in lista if d is not cand[0]]
                cambio = True
        if cambio:
            run["valor"] = self.mercado.valorar(run["loot"])
            self.recibir_run(run)

    def miniatura(self, especie, lado=34):
        """Miniatura de la especie si ya la recortaste del mercado, o None."""
        if not especie:
            return None
        if especie in self._mini:
            return self._mini[especie]
        foto = None
        ruta = os.path.join(SPRITES, re.sub(r"[^A-Za-z0-9_-]", "_", especie) + ".png")
        if os.path.exists(ruta):
            try:
                from PIL import ImageTk
                foto = ImageTk.PhotoImage(Image.open(ruta).resize((lado, lado), Image.LANCZOS))
            except Exception:
                logging.error(traceback.format_exc())
        self._mini[especie] = foto
        return foto

    def fila_digimon(self, especie, texto, precio, color, color_precio):
        fr = tk.Frame(self.dg_lista, bg=FONDO)
        fr.pack(fill="x", padx=6, pady=2)
        foto = self.miniatura(especie)
        caja = tk.Label(fr, bg="#1B3128", width=34, height=34)
        if foto:
            caja.configure(image=foto)
        else:
            caja.configure(text="?", fg=GRIS, font=("Segoe UI", 10), width=3, height=1)
        caja.pack(side="left", padx=(0, 8))
        tk.Label(fr, text=texto, fg=color, bg=FONDO, font=("Segoe UI", 9), anchor="w",
                 justify="left").pack(side="left")
        tk.Label(fr, text=precio, fg=color_precio, bg=FONDO, font=("Consolas", 9)).pack(side="right")

    def pintar_digimon(self):
        for c in self.dg_lista.winfo_children():
            c.destroy()
        filas = self.dg_actual
        if self.capturas_vivo and not filas:      # durante la run: lo que se unió, sin calidad aún
            self.dg_lbl.config(text=tr("cap_titulo", n=len(self.capturas_vivo)))
            for d in self.capturas_vivo[-6:]:
                p, _, _ = self.mercado.precio_digimon(d)
                self.fila_digimon(d["species"], d["species"] + (f"  Lv. {d['level']}" if d.get("level") else "")
                                  + "\nQ?", ("~" + self.mercado.desglose(p)) if p else tr("sin_precio"), TEXTO, GRIS)
            tk.Label(self.dg_lista, text=tr("cap_copiar"), fg=GRIS, bg=FONDO, font=("Segoe UI", 8),
                     wraplength=ANCHO - 40, justify="left").pack(anchor="w", padx=8, pady=(2, 4))
            self.dg_btn.config(text="")
            self.dg.pack(fill="x", padx=14, pady=(0, 8), before=self.pie)
            self.ajustar()
            return
        tot = sum(f["car"] or 0 for f in filas)
        self.dg_lbl.config(text=tr("dg_titulo", n=len(filas), plane=self.mercado.plane(tot)))
        for f in filas[:6]:
            d = f["datos"]
            q = d.get("quality")
            col = ORO if q is not None and q >= 95 else VERDE if q is not None and q >= 85 else TEXTO
            self.fila_digimon(d.get("species"),
                              f"{d.get('species')}" + (f"  Lv. {d['level']}" if d.get("level") else "")
                              + f"\nQ{q} {digimon.calidad(q) or ''} · {d.get('stage') or ''}",
                              self.mercado.desglose(f["car"]) if f["car"] else tr("sin_precio"),
                              col, TEXTO if f["car"] else GRIS)
        if len(filas) > 6:
            tk.Label(self.dg_lista, text=tr("dg_mas", n=len(filas) - 6), fg=GRIS, bg=FONDO,
                     font=("Segoe UI", 8)).pack(anchor="w", padx=8)
        poco = [f for f in filas[:6] if f["car"] and not f.get("fiable", True)]
        if poco:
            tk.Label(self.dg_lista, text=tr("dg_poco", lista=", ".join(f["datos"]["species"] for f in poco)),
                     fg=AVISO, bg=FONDO, font=("Segoe UI", 8), wraplength=ANCHO - 40,
                     justify="left").pack(anchor="w", padx=8)
        self.dg_btn.config(text=tr("dg_sumar") if self.ultima else "")
        self.dg.pack(fill="x", padx=14, pady=(0, 8), before=self.pie)
        self.ajustar()

    def sumar_digimon(self):
        if not self.ultima or not self.dg_actual:
            return
        run = self.ultima
        for f in self.dg_actual:
            run["loot"].append({"tipo": "digimon", "nombre": f["datos"].get("species"), "datos": f["datos"]})
        run["valor"] = self.mercado.valorar(run["loot"])
        self.dg_actual = []
        self.dg.pack_forget()
        self.recibir_run(run)

    # ----- corrección a mano
    def corregir(self):
        if not self.ultima:
            return
        run = self.ultima
        d = tk.Toplevel(self.root)
        d.title(tr("c_titulo"))
        d.attributes("-topmost", True)
        d.configure(bg=FONDO)
        tk.Label(d, text=tr("c_ayuda"), fg=GRIS, bg=FONDO, justify="left",
                 font=("Consolas", 9)).pack(padx=10, pady=8, anchor="w")
        txt = tk.Text(d, width=64, height=16, bg=PANEL, fg=TEXTO, insertbackground=TEXTO, font=("Consolas", 10))
        txt.pack(padx=10)
        txt.insert("1.0", self._a_texto(run))
        err = tk.Label(d, text="", fg=ROJO, bg=FONDO)

        def guardar():
            try:
                self._de_texto(run, txt.get("1.0", "end"))
            except Exception as e:
                err.config(text=tr("c_error", e=e))
                return
            run["valor"] = self.mercado.valorar(run["loot"])
            run["corregida"] = True
            self.recibir_run(run)
            d.destroy()
        err.pack()
        ttk.Button(d, text=tr("c_guardar"), command=guardar).pack(pady=8)

    def _a_texto(self, run):
        parte = "part" if i18n.IDIOMA == "en" else "parte"
        lin = [f"run: {run.get('domain') or ''} Lv {run.get('lv') or ''} | "
               f"{dur(run.get('duracion')) if run.get('duracion') else ''}"]
        for e in run["loot"]:
            if e.get("tipo") == "parte":
                mods = ", ".join(self.mercado.mod_nombre.get(m, str(m)) + (f" T{T}" if T else "")
                                 for m, T in (e.get("mods") or []))
                lin.append(f"{parte}: {e['nombre']} Lv {e.get('lv') or ''} {e.get('rareza') or ''}"
                           f"{' glitched' if e.get('glitched') else ''}{' salvaged' if e.get('salvageada') else ''}"
                           + (f" | {mods}" if mods else ""))
            elif e.get("tipo") == "digimon":
                continue
            elif e.get("tipo") == "domain":
                lin.append(f"domain: {e['nombre']} Lv {e.get('lv') or ''} {e.get('rareza') or ''}"
                           f"{' glitched' if e.get('glitched') else ''}")
            else:
                lin.append(f"{e.get('cant', 1)} x {e['nombre']}")
        return "\n".join(lin)

    def _de_texto(self, run, texto):
        loot = [e for e in run["loot"] if e.get("tipo") == "digimon"]     # los Digimon sumados se conservan
        LVR = re.compile(r"\bLv\.?\s*(\d+)", re.I)
        for raw in texto.splitlines():
            l = raw.strip()
            if not l:
                continue
            low = l.lower()
            if low.startswith("run:"):
                cab, _, t = l[4:].partition("|")
                m = LVR.search(cab)
                run["domain"] = self.mercado.nombre_domain(cab[:m.start()] if m else cab) or run.get("domain")
                if m:
                    run["lv"] = int(m.group(1))
                tm = re.match(r"\s*(?:(\d+):)?(\d+):(\d+)\s*$", t)
                if tm:
                    h, mi, s = int(tm.group(1) or 0), int(tm.group(2)), int(tm.group(3))
                    run["duracion"], run["duracion_fuente"] = h * 3600 + mi * 60 + s, "manual"
                continue
            if low.startswith(("parte:", "part:", "domain:")):
                tipo = "domain" if low.startswith("domain:") else "parte"
                cuerpo, _, mods_txt = l.split(":", 1)[1].partition("|")
                m = LVR.search(cuerpo)
                nom = (cuerpo[:m.start()] if m else cuerpo)
                nom = re.sub(r"\b(salvaged|glitched)\b", "", nom, flags=re.I).strip()
                resto = (cuerpo[m.end():] if m else cuerpo).lower()
                rar = next((r for r in ("Basic", "Common", "Rare") if r.lower() in resto), None)
                real = self.mercado.nombre_parte(nom) if tipo == "parte" else self.mercado.nombre_domain(nom)
                if not real:
                    raise ValueError(raw)
                e = {"tipo": tipo, "nombre": real, "lv": int(m.group(1)) if m else None, "rareza": rar,
                     "glitched": "glitched" in resto, "leido": nom}
                if "salvaged" in cuerpo.lower():
                    e["salvageada"] = True
                if tipo == "parte" and mods_txt.strip():
                    mods = []
                    for mt in mods_txt.split(","):
                        tt = re.search(r"\bT([1-5])\b", mt)
                        mid = self.mercado.nombre_mod(re.sub(r"\bT[1-5]\b", "", mt))
                        if mid is None:
                            raise ValueError(mt.strip())
                        mods.append((mid, int(tt.group(1)) if tt else None))
                    e["mods"] = mods
                loot.append(e)
                continue
            m = re.match(r"(\d+)\s*[x×]\s*(.+)", l, re.I)
            cant, nom = (int(m.group(1)), m.group(2)) if m else (1, l)
            real = self.mercado.nombre_obj(nom)
            if not real:
                raise ValueError(raw)
            loot.append({"tipo": None, "nombre": real, "cant": cant, "leido": nom})
        run["loot"] = loot

    def correr(self):
        self.win.deiconify()
        self.root.mainloop()


if __name__ == "__main__":
    try:
        App().correr()
    except SystemExit:
        pass
    except Exception:
        logging.error(traceback.format_exc())
        raise
