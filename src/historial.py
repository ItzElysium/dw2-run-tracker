"""Genera historial.html (se abre en el navegador) a partir de datos/runs.jsonl."""
import json, html, time

PLANTILLA = r"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Historial de runs · DW2</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{margin:0;background:#0D1814;color:#E6F0EA;font-family:Segoe UI,Inter,system-ui,sans-serif}
.w{max-width:1200px;margin:0 auto;padding:32px 20px;display:flex;flex-direction:column;gap:22px}
h1{margin:0;font-size:28px}.sub{color:#9DB5A8;font-size:14px}
.top{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:14px}
.btns{display:flex;flex-wrap:wrap;gap:8px}
button{min-height:40px;padding:0 16px;border-radius:8px;border:1px solid #2A4A3C;background:transparent;color:#9DB5A8;font:500 14px inherit;cursor:pointer}
button.on{background:#16261F;color:#E6F0EA}button.pri{background:#4FD1A5;border-color:#4FD1A5;color:#0D1814;font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.k{background:#16261F;border:1px solid #2A4A3C;border-radius:10px;padding:16px;display:flex;flex-direction:column;gap:6px}
.k span{font-size:13px;color:#9DB5A8}.k b{font:700 26px Consolas,monospace}
.row{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start}
.tbl{flex:999 1 640px;min-width:0;background:#16261F;border:1px solid #2A4A3C;border-radius:10px;overflow:hidden}
.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px;min-width:760px}
th{font-weight:500;text-align:left;color:#9DB5A8;font-size:12px;text-transform:uppercase;letter-spacing:.06em;padding:12px 10px}
td{padding:11px 10px;border-top:1px solid #1F3A2F}tr.r{cursor:pointer}tr.r:hover{background:#1B3128}
.n{font-family:Consolas,monospace}.oro{color:#F2C94C}.verde{color:#4FD1A5}.gris{color:#9DB5A8}.rojo{color:#F28B82}
td.d{background:#0F1E19;padding:12px 18px;font-size:13px;line-height:1.6}
.side{flex:1 1 300px;min-width:0;display:flex;flex-direction:column;gap:16px}
.card{background:#16261F;border:1px solid #2A4A3C;border-radius:10px;padding:16px;display:flex;flex-direction:column;gap:10px}
.bar{height:6px;border-radius:3px;background:#0D1814}.bar i{display:block;height:6px;border-radius:3px;background:#4FD1A5}
.lin{display:flex;justify-content:space-between;font-size:13px;gap:8px}
.vacio{padding:24px;color:#9DB5A8}
</style></head><body><div class="w">
<div class="top"><div><h1>Historial de runs</h1>
<div class="sub">Precios de dw2o.cc (__PRECIOS__) · valores en Toy Plane · ~ = tiempo aproximado</div></div>
<div class="btns"><button data-f="hoy" class="on">Hoy</button><button data-f="7">7 días</button><button data-f="todo">Todo</button>
<button class="pri" id="csv">Exportar CSV</button></div></div>
<div class="kpis"><div class="k"><span>Runs</span><b id="k1">0</b></div><div class="k"><span>Valor total</span><b class="oro" id="k2">0</b></div>
<div class="k"><span>Plane por hora (en domain)</span><b class="verde" id="k3">—</b></div><div class="k"><span>Mejor domain por hora</span><b id="k4" style="font:700 18px Segoe UI,sans-serif">—</b></div></div>
<div class="row"><div class="tbl"><div class="scroll"><table><thead><tr><th>Hora</th><th>Domain</th><th>Pisos</th><th>Tiempo</th><th>Lo que más valió</th><th style="text-align:right">Valor</th><th style="text-align:right">Plane/h</th></tr></thead>
<tbody id="tb"></tbody></table></div><div class="gris" style="padding:12px 16px;border-top:1px solid #1F3A2F;font-size:13px">Clic en una run para ver todo el loot. Para corregir una lectura usa "Corregir" en la ventanita.</div></div>
<div class="side"><div class="card"><b style="font-size:14px">Promedio por domain</b><div id="dom"></div></div>
<div class="card"><b style="font-size:14px">Tasas de cambio</b><div class="n gris" style="font-size:13px;line-height:1.7">__TASAS__</div></div></div></div>
</div>
<script>
const RUNS=__DATOS__;
let filtro="hoy";
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const dur=s=>{if(!s)return"—";s=Math.round(s);const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return h?`${h}:${String(m).padStart(2,"0")}:${String(x).padStart(2,"0")}`:`${m}:${String(x).padStart(2,"0")}`};
function sel(){const now=Date.now()/1000,d=new Date();d.setHours(0,0,0,0);
 return RUNS.filter(r=>filtro=="todo"||(filtro=="7"?r.fin>now-7*86400:r.fin>=d.getTime()/1000))}
function pinta(){const rs=sel().slice().sort((a,b)=>b.fin-a.fin);
 const tot=rs.reduce((s,r)=>s+r.valor.plane,0),seg=rs.reduce((s,r)=>s+(r.duracion||0),0),conT=rs.filter(r=>r.duracion).reduce((s,r)=>s+r.valor.plane,0);
 k1.textContent=rs.length;k2.textContent=tot.toFixed(2)+" Plane";k3.textContent=seg?(conT/(seg/3600)).toFixed(1):"—";
 const g={};rs.forEach(r=>{if(!r.duracion)return;const k=(r.domain||"?")+" Lv. "+(r.lv??"?");(g[k]=g[k]||{v:0,s:0,n:0});g[k].v+=r.valor.plane;g[k].s+=r.duracion;g[k].n++});
 const ds=Object.entries(g).map(([k,o])=>[k,o.v/(o.s/3600),o.n]).sort((a,b)=>b[1]-a[1]);const mx=ds.length?ds[0][1]:1;
 k4.textContent=ds.length?ds[0][0]:"—";
 dom.innerHTML=ds.length?ds.map(([k,v,n])=>`<div class="lin"><span>${esc(k)} <span class="gris">(${n})</span></span><span class="n verde">${v.toFixed(1)} /h</span></div><div class="bar"><i style="width:${Math.max(3,100*v/mx)}%"></i></div>`).join(""):'<span class="gris" style="font-size:13px">Sin runs con tiempo todavía.</span>';
 tb.innerHTML=rs.length?rs.map((r,i)=>{const t=new Date(r.fin*1000),top=r.valor.filas[0];
  const ph=r.duracion?(r.valor.plane/(r.duracion/3600)).toFixed(1):"—";
  return `<tr class="r" data-i="${i}"><td class="n">${t.toLocaleDateString()} ${t.toLocaleTimeString().slice(0,5)}</td><td>${esc(r.domain)} Lv. ${esc(r.lv)}</td><td class="n">${esc(r.floors??"—")}</td><td class="n">${r.duracion_fuente=="aprox"?"~":""}${dur(r.duracion)}</td><td>${top?esc(top.item)+(top.cant>1?" ×"+top.cant:""):'<span class="gris">nada valioso</span>'}</td><td class="n oro" style="text-align:right">${r.valor.plane.toFixed(2)}</td><td class="n" style="text-align:right">${ph}</td></tr>
  <tr hidden id="d${i}"><td class="d" colspan="7">${r.valor.filas.map(f=>`<div class="lin"><span>${esc(f.item)}${f.cant>1?" ×"+f.cant:""} <span class="gris">· ${esc(f.fuente)}</span></span><span class="n">${esc(f.texto)}</span></div>`).join("")}
  ${r.valor.ignorados.length?`<div class="gris" style="margin-top:8px">Ignorados: ${r.valor.ignorados.map(x=>esc(x.item)+" ("+esc(x.motivo)+")").join("; ")}</div>`:""}
  <div class="gris" style="margin-top:6px">EXP +${esc(r.exp??"?")} · bits +${esc(r.bits??"?")} · batallas ${esc(r.battles??"?")}${r.corregida?" · corregida a mano":""}${r.captura?` · <a style="color:#4FD1A5" href="${esc(r.captura.replace(/\\/g,"/"))}">captura</a>`:""}</div></td></tr>`}).join(""):'<tr><td class="vacio" colspan="7">Todavía no hay runs en este periodo.</td></tr>';
 document.querySelectorAll("tr.r").forEach(tr=>tr.onclick=()=>{const d=document.getElementById("d"+tr.dataset.i);d.hidden=!d.hidden});}
document.querySelectorAll("[data-f]").forEach(b=>b.onclick=()=>{filtro=b.dataset.f;document.querySelectorAll("[data-f]").forEach(x=>x.classList.toggle("on",x==b));pinta()});
csv.onclick=()=>{const rs=sel(),q=s=>'"'+String(s??"").replace(/"/g,'""')+'"';
 const L=[["fecha","domain","nivel","pisos","batallas","segundos","tiempo_aprox","valor_plane","valor_car","exp","bits","items_valorados"].join(",")];
 rs.forEach(r=>L.push([new Date(r.fin*1000).toISOString(),q(r.domain),r.lv??"",r.floors??"",r.battles??"",r.duracion??"",r.duracion_fuente=="aprox"?1:0,r.valor.plane,r.valor.car,r.exp??"",r.bits??"",q(r.valor.filas.map(f=>f.item+" x"+f.cant+" = "+f.texto).join("; "))].join(",")));
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob(["﻿"+L.join("\n")],{type:"text/csv"}));a.download="runs_dw2.csv";a.click()};
pinta();
</script></body></html>"""


EN = [
    ('<html lang="es">', '<html lang="en">'),
    ("Historial de runs · DW2", "Run history · DW2"),
    (">Historial de runs<", ">Run history<"),
    ("Precios de dw2o.cc (", "Prices from dw2o.cc ("),
    ("valores en Toy Plane · ~ = tiempo aproximado", "values in Toy Plane · ~ = approximate time"),
    (">Hoy<", ">Today<"), (">7 días<", ">7 days<"), (">Todo<", ">All<"), (">Exportar CSV<", ">Export CSV<"),
    (">Valor total<", ">Total value<"), (">Plane por hora (en domain)<", ">Plane per hour (in domain)<"),
    (">Mejor domain por hora<", ">Best domain per hour<"),
    (">Hora<", ">Time<"), (">Pisos<", ">Floors<"), (">Tiempo<", ">Duration<"),
    (">Lo que más valió<", ">Top item<"), (">Valor<", ">Value<"),
    ("Clic en una run para ver todo el loot. Para corregir una lectura usa \"Corregir\" en la ventanita.",
     "Click a run to see all its loot. To fix a reading use \"Fix\" in the overlay."),
    (">Promedio por domain<", ">Average per domain<"), (">Tasas de cambio<", ">Exchange rates<"),
    ("nada valioso", "nothing valuable"), ("Ignorados: ", "Ignored: "), ("batallas ", "battles "),
    (" · corregida a mano", " · fixed by hand"), (">captura<", ">screenshot<"),
    ("Sin runs con tiempo todavía.", "No timed runs yet."),
    ("Todavía no hay runs en este periodo.", "No runs in this period yet."),
    ("actualizados hace", "updated"), (" min\"", " min ago\""),
]


def generar(runs, mercado, ruta, idioma="es"):
    ligeras = []
    for r in runs:
        ligeras.append({k: r.get(k) for k in ("id", "fin", "duracion", "duracion_fuente", "domain", "lv", "floors",
                                               "battles", "exp", "bits", "valor", "captura", "corregida")})
    datos = json.dumps(ligeras, ensure_ascii=False).replace("</", "<\\/")
    mins = int((time.time() - mercado.cargado_en) / 60)
    out = (PLANTILLA.replace("__DATOS__", datos)
           .replace("__TASAS__", "<br>".join(html.escape(x) for x in mercado.tasas_texto()))
           .replace("__PRECIOS__", f"actualizados hace {mins} min"))
    if idioma == "en":
        out = out.replace(f"actualizados hace {mins} min", f"updated {mins} min ago")
        for a, b in EN:
            out = out.replace(a, b)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(out)
    import os
    os.replace(tmp, ruta)
