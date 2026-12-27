#!/usr/bin/env python3
"""
f21_analiza_reel.py — Análisis completo del reel 961583560339072 y de sus 77 comentarios.
Cruza los comentaristas con los seguidores de las capturas del 10-oct.
Salida: f21_reel.json + reportes/REEL_961583560339072_ANALISIS.md
"""
import json, os, re
from collections import Counter, defaultdict

HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
REP = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"

reel = json.load(open(os.path.join(HERE, "f19_reacciones.json")))[0]
coms = json.load(open(os.path.join(HERE, "f19_comentarios.json")))
posts = json.load(open(os.path.join(HERE, "f19_pagina.json")))

SEG_CAPTURAS = {"dxandi 2.0", "relleno de puerco doña camí", "sol villegas", "alejandra álvarez del castillo",
                "rosaura ramírez", "isabel medina", "vicky de la parra", "abigall gutiérrez", "abigail gutiérrez"}

def toint(x):
    try:
        return int(str(x).strip())
    except Exception:
        return 0

def norm(s):
    s = (s or "").strip().lower()
    return re.sub(r"\s+", " ", s)

filas = []
for c in coms:
    filas.append({
        "autor": c.get("profileName"), "autor_id": c.get("profileId"),
        "url_autor": c.get("profileUrl"), "texto": (c.get("text") or "").strip(),
        "likes": toint(c.get("likesCount")), "respuestas": toint(c.get("commentsCount")),
        "fecha": c.get("date"), "profundidad": c.get("threadingDepth"),
        "id": c.get("commentId") or c.get("id"), "url": c.get("commentUrl"),
        "en_capturas": norm(c.get("profileName")) in SEG_CAPTURAS,
    })

autores = Counter(f["autor"] for f in filas if f["autor"])
por_likes = sorted([f for f in filas if f["likes"] > 0], key=lambda x: -x["likes"])
con_resp = [f for f in filas if f["respuestas"]]
menciones = Counter()
for f in filas:
    for m in re.findall(r"@([\wÁÉÍÓÚÑáéíóúñ\. ]{3,30})", f["texto"] or ""):
        menciones[m.strip()] += 1

R = {
    "reel": {"url": reel["facebookUrl"], "id": reel["facebookId"], "post_id": reel.get("post_id"),
             "fecha_publicacion_epoch": reel.get("creation_time"),
             "mensaje": (reel.get("message") or {}).get("text"),
             "likes": reel.get("likes"), "comentarios": reel.get("total_comment_count"),
             "compartidos": reel.get("share_count_reduced"),
             "duracion_ms": (reel.get("short_form_video_context") or {}).get("video", {}).get("playable_duration_in_ms"),
             "privacidad": (reel.get("privacy_scope") or {}).get("description"),
             "es_anuncio_para_fb": (reel.get("transparency_ad_info") or {}).get("should_display_ad_info"),
             "page_ad_library": reel.get("pageAdLibrary"),
             "page_id": (reel.get("pageAdLibrary") or {}).get("id"),
             "perfil_responsable_id": reel.get("pageName")},
    "comentarios": {"total": len(filas), "autores_distintos": len(autores),
                    "con_respuestas": len(con_resp), "suma_likes": sum(f["likes"] for f in filas),
                    "con_likes": len(por_likes), "menciones": dict(menciones.most_common(10))},
    "detalle": filas,
}
json.dump(R, open(os.path.join(HERE, "f21_reel.json"), "w"), ensure_ascii=False, indent=1, default=str)

L = []
w = L.append
w("# Reel `961583560339072` — análisis completo")
w("")
w("**URL:** https://www.facebook.com/reel/961583560339072  ·  **post_id:** `122108346879494122`")
w("**Autor:** perfil responsable `61594823667553` (página `1381316491723323`)  ·  **Privacidad:** pública")
w("**Fuente:** actores oficiales de Apify (Facebook Posts Scraper, Facebook Comments Scraper) + capturas del 10-oct.")
w("")
w("## 1. Métricas")
w("")
w("| Métrica | Valor |")
w("|---|---|")
w(f"| Likes / reacciones | **{R['reel']['likes']}** |")
w(f"| Comentarios | **{R['reel']['comentarios']}** |")
w(f"| Compartidos | **{R['reel']['compartidos']}** |")
w(f"| Duración del video | {R['reel']['duracion_ms']} ms ({round((R['reel']['duracion_ms'] or 0)/1000,1)} s) |")
w(f"| ¿Facebook lo marca como anuncio? | **{R['reel']['es_anuncio_para_fb']}** (`transparency_ad_info.should_display_ad_info`) |")
w(f"| Ad Library de la página | id `{R['reel']['page_id']}` · token `{R['reel']['page_ad_library'].get('uri_token')}` |")
w("")
w("## 2. Texto íntegro de la publicación")
w("")
w("> " + (R["reel"]["mensaje"] or "").replace("\n", "\n> "))
w("")
w("## 3. Comentarios")
w("")
w(f"**{R['comentarios']['total']} comentarios** de **{R['comentarios']['autores_distintos']} autores distintos** "
  f"({R['comentarios']['total'] - R['comentarios']['autores_distintos']} repeticiones); "
  f"{R['comentarios']['suma_likes']} likes acumulados, {R['comentarios']['con_likes']} comentarios con al menos un like, "
  f"{R['comentarios']['con_respuestas']} con respuestas.")
w("")
w("### 3.1 Comentarios ordenados por likes")
w("")
w("| # | Autor | Likes | Texto |")
w("|---|---|---|---|")
for i, f in enumerate(sorted(filas, key=lambda x: -x["likes"])[:40], 1):
    t = (f["texto"] or "").replace("|", "\\|").replace("\n", " ")[:170]
    marca = " ⚑" if f["en_capturas"] else ""
    w(f"| {i} | {f['autor']}{marca} | {f['likes']} | {t} |")
w("")
w("### 3.2 Todos los autores que aparecen más de una vez")
w("")
w("| Autor | Comentarios |")
w("|---|---|")
multi = [(a, n) for a, n in autores.most_common() if n > 1]
if multi:
    for a, n in multi:
        w(f"| {a} | {n} |")
else:
    w("| — | ninguno comenta dos veces |")
w("")
w("### 3.3 Comentaristas que también aparecen como seguidores en las capturas")
w("")
hit = [f for f in filas if f["en_capturas"]]
if hit:
    for f in hit:
        w(f"- **{f['autor']}** — «{(f['texto'] or '')[:110]}»")
else:
    w("Ninguno de los 8 seguidores capturados aparece comentando este reel.")
w("")
w("## 4. Publicaciones de la página (línea editorial, más reciente primero)")
w("")
w("| Fecha | Texto | Enlace |")
w("|---|---|---|")
for p in posts:
    t = (p.get("text") or "").replace("|", "\\|").replace("\n", " ")[:130]
    if not t:
        continue
    w(f"| {str(p.get('time'))[:10]} | {t} | {str(p.get('url'))[:60]} |")
w("")
open(os.path.join(REP, "REEL_961583560339072_ANALISIS.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")

print("JSON -> f21_reel.json")
print("MD   -> reportes/REEL_961583560339072_ANALISIS.md")
print(f"\nmétricas: likes={R['reel']['likes']} comentarios={R['reel']['comentarios']} compartidos={R['reel']['compartidos']}")
print(f"comentarios: {R['comentarios']['total']} de {R['comentarios']['autores_distintos']} autores; "
      f"likes acumulados {R['comentarios']['suma_likes']}")
print("\nTop 12 por likes:")
for f in sorted(filas, key=lambda x: -x["likes"])[:12]:
    print(f"  {f['likes']:>3} | {str(f['autor'])[:30]:32} | {(f['texto'] or '')[:88]}")
print("\ncomentaristas que también están en las capturas:", [f["autor"] for f in hit] or "ninguno")
