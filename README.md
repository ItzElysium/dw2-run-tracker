# DW2 Run Tracker

**Español** · [English](#english)

Herramienta hecha por fans para **DW2 Online**. Mide cada domain run, lee el *Run Summary* y te dice cuánto valió lo que obtuviste en las monedas del juego (Toy Plane, Boat, Tank, Truck, Car), cuánto tardaste y cuántos **Plane por hora** estás ganando.

## Qué hace

- **Detecta solo la entrada al domain**: reconoce el cuadro del piso ("Web 1F") y arranca el cronómetro.
- **Lee el Run Summary**: domain, nivel, pisos, batallas, EXP, bits, ítems, partes y domains obtenidos. Si la lista es larga, desplázala con la rueda y la herramienta va sumando lo nuevo.
- **Valora el loot** con precios reales del mercado ([dw2o.cc](https://dw2o.cc)):
  - Objetos: solo los que se venden con frecuencia (≥ 20 ventas en 14 días). Los Disks no cuentan.
  - Domains: solo si son Glitched.
  - Partes: solo con mods de farmeo valiosos (Reserve EXP, EXP, Toy find, Twin Roll, Gift accept; o Duplicate stat chip / Duplicate toy / Gift keeper en T1–T2) o si son Glitched. Selecciona la parte en el resumen y la herramienta lee sus mods.
  - Digimon: copia tus Digimon desde el juego (exportar) y la herramienta los valora por especie, etapa y Quality (Normal 0–59, Fine 60–84, Rare 85–94, Perfect 95–100).
- **Miniaturas de tus Digimon**: al abrir el mercado de Digimon del juego, el tracker recorta el modelo de cada tarjeta que ves y lo guarda solo en tu PC (`sprites\`). Desde ahí, tus capturas y Digimon copiados aparecen con su miniatura. El repositorio no incluye ninguna imagen del juego.
- **Ventanita encima del juego** con la última run, el total de la sesión y Plane/hora. Se arrastra desde la barra de arriba.
- **Historial** en el navegador: todas tus runs, promedio por domain y exportar a CSV.
- Español e inglés.

## Instalación

1. Descarga `DW2RunTracker-Setup-x.y.z.exe` desde [Releases](https://github.com/ItzElysium/dw2-run-tracker/releases/latest).
2. Ábrelo y sigue el asistente. No pide permisos de administrador.
3. Windows puede mostrar "Windows protegió su PC" porque el instalador no está firmado: pulsa **Más información → Ejecutar de todas formas**.
4. Juega en **modo ventana**.

## Uso

| Tecla / botón | Qué hace |
|---|---|
| F8 | Marca a mano la entrada al domain (solo si la detección automática no la vio) |
| F9 | Muestra u oculta la ventanita |
| ☰ → Reiniciar sesión | Pone en cero los contadores de la sesión (el historial no se borra) |
| ☰ → English / Español | Cambia el idioma |
| Corregir | Edita la última run si algo se leyó mal |
| Historial | Abre el historial en el navegador |

Tus datos se guardan en `%LOCALAPPDATA%\DW2RunTracker` (runs, capturas del resumen y registro de errores).

## Seguridad y privacidad

- Solo **mira la ventana del juego** (capturas de pantalla) y lee el texto con OCR local. **No** lee la memoria del juego, **no** modifica sus archivos y **no** envía nada al juego.
- Lo único que descarga de internet son los precios públicos de dw2o.cc (como máximo cada 10 minutos) y la comprobación de nueva versión en GitHub.
- Las capturas se quedan en tu PC.

## Si el juego se actualiza

La herramienta depende de lo que se ve en pantalla: el título **Run Summary**, la fila *Floors / Battles / EXP*, los títulos *Items / Parts / Domains* y el cuadro del piso en el domain. Si una actualización cambia esos textos o su posición, abre un *issue* con una captura del Run Summary y del domain, y el archivo `tracker.log`.

## Desde el código fuente

Requiere Python 3.11 o más reciente. Ejecuta `iniciar.bat` (crea el entorno e instala las dependencias la primera vez).

---

<a name="english"></a>
# DW2 Run Tracker (English)

Fan-made tool for **DW2 Online**. It times every domain run, reads the *Run Summary* and tells you what your loot is worth in the game's trade currencies (Toy Plane, Boat, Tank, Truck, Car), how long the run took and your **Plane per hour**.

## Features

- **Detects domain entry automatically** from the floor box ("Web 1F") and starts the timer.
- **Reads the Run Summary**: domain, level, floors, battles, EXP, bits, items, parts and domains. Long lists can be scrolled; new rows are merged in.
- **Prices your loot** with real market data from [dw2o.cc](https://dw2o.cc):
  - Items: only frequently traded ones (≥ 20 sales in 14 days). Disks are skipped.
  - Domains: only Glitched ones.
  - Parts: only with valuable farming mods (Reserve EXP, EXP, Toy find, Twin Roll, Gift accept; or Duplicate stat chip / Duplicate toy / Gift keeper at T1–T2) or Glitched. Select the part in the summary so its mods can be read.
  - Digimon: copy (export) your Digimon in game and the tool prices them by species, stage and Quality (Normal 0–59, Fine 60–84, Rare 85–94, Perfect 95–100).
- **Digimon thumbnails**: when you open the in-game Digimon market, the tracker crops the model from each card you see and keeps it on your PC only (`sprites\`). Captures and copied Digimon then show their thumbnail. No game images ship with this repository.
- **Overlay** on top of the game with the last run, session total and Plane/hour. Drag it from the top bar.
- **History page** in your browser: every run, average per domain, CSV export.
- Spanish and English.

## Install

1. Download `DW2RunTracker-Setup-x.y.z.exe` from [Releases](https://github.com/ItzElysium/dw2-run-tracker/releases/latest).
2. Run it and follow the wizard. No admin rights needed.
3. Windows may show "Windows protected your PC" because the installer is not code-signed: click **More info → Run anyway**.
4. Play in **windowed mode**.

## Usage

| Key / button | What it does |
|---|---|
| F8 | Manually mark domain entry (only if auto-detection missed it) |
| F9 | Show / hide the overlay |
| ☰ → Reset session | Resets session counters (history is kept) |
| ☰ → English / Español | Switch language |
| Fix | Edit the last run if something was misread |
| History | Open the history page |

Data is stored in `%LOCALAPPDATA%\DW2RunTracker`.

## Safety and privacy

- It only **looks at the game window** (screenshots) and reads text with local OCR. It does **not** read game memory, does **not** modify game files and sends **nothing** to the game.
- The only internet requests are the public dw2o.cc prices (at most every 10 minutes) and a GitHub update check.

## If the game updates

Detection relies on on-screen text: the **Run Summary** title, the *Floors / Battles / EXP* row, the *Items / Parts / Domains* headers and the in-domain floor box. If an update changes them, open an issue with screenshots of the Run Summary and of a domain floor, plus `tracker.log`.

## License

MIT. Not affiliated with the DW2 Online team or with dw2o.cc.
