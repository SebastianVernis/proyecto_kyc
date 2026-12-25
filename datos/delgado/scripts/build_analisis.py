#!/usr/bin/env python3
"""Consolida el campo de escucha sobre Juan Manuel Delgado (asesor legal de 'El Mayo')
en clusters, métricas de difusión y tablas para el informe.
Entradas: piezas_maestro.json, fb_delgado.json, tweets_sujeto.json, youtube_sujeto.json,
crawler_origenes.json (piezas de origen 2025). Salida: analisis.json
"""
import json, re, unicodedata, collections
from datetime import datetime

BASE = "/mnt/disco2/projects/kyc/proyecto_kyc/datos/delgado/"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)

# ---------- reglas de cluster (orden importa) ----------
def cluster_of(texto, fecha=""):
    t = norm(texto)
    f = (fecha or "")[:10]
    if re.search(r"\b92\b|destierro de 92|traslados a estados unidos|traslados de capos|capos a ee", t) and f >= "2026-11":
        return "C4_92traslados"
    if re.search(r"morena|sheinbaum|anabel hernandez|filtr(?:an|o) fotos|4t|embarrados|presirvienta|cercan[oa]s? a (sheinbaum|morena)|ligad|vinculad.*(morena|sheinbaum)", t):
        return "C1_morena"
    if re.search(r"brazo juridico|abogados del narco|abogados del crimen|metidos hasta el cuello|z-?40|trevino|galardonado|denuncia por vincularlo|narcoabogado|criminal organizado|delincuencia organizada", t):
        return "C2_narcoabogados"
    if re.search(r"repatria|extradit|consular|pena de muerte|cadena perpetua|secuestro", t):
        return "C3_repatriacion"
    if re.search(r"honorario|no cobra|ni un peso|entrevista|asesor legal del mayo|defensor|perfil", t):
        return "C5_perfil"
    return "C6_otro"

CLUSTER_LABEL = {
    "C1_morena": "Vínculos con Morena/Sheinbaum",
    "C2_narcoabogados": "«Narcoabogados» / brazo jurídico del narco",
    "C3_repatriacion": "Repatriación y extradición de 'El Mayo' (contexto)",
    "C4_92traslados": "«Secuestro» y 92 traslados a EE.UU. (2026)",
    "C5_perfil": "Perfil y entrevistas (neutral)",
    "C6_otro": "Amplificación neutra (notas/compartidos sin encuadre negativo)",
}
NEGATIVOS = {"C1_morena", "C2_narcoabogados", "C4_92traslados"}

# En redes la negatividad no se decide por el cluster: se decide por el encuadre
# propio de la publicación (sus primeros 200 caracteres o frases de ataque).
SOCIAL_NEG = re.compile(
    r"#narco|narcoabogad|n4rc0|embarrados|presirvienta|metidos hasta el cuello|"
    r"abogados del narco|del narco, metidos|cercano a la 4t|candidato a juez|"
    r"v[ií]nculos con morena|brazo jur[ií]dico|defensor de miguel|"
    r"tambi[eé]n es abogado del|se[nñ]alad|presunto asesor|galardonado a|"
    r"pas[oó] de recibir galardones|filtran fotos|ligad[oa]s? a|sospechos|encubr|"
    r"abogado del mayo[^.]{0,80}morena|abogado de narco|92 narcos",
    re.I)

def social_negativo(texto):
    return bool(SOCIAL_NEG.search((texto or "")[:220]))

# homónimos a excluir en redes
HOMONYM = re.compile(r"pachitea|panao|falera|chacchapada|per[uú]|ta[ií]na|manni|manny delgado|falleci[oó]|obituar|uaslp|productor|historiador", re.I)

items = []

# ---------- 1) prensa ----------
piezas = json.load(open(BASE + "piezas_maestro.json"))
for p in piezas:
    c = cluster_of(p["title"], p["date"])
    items.append({
        "tipo": "prensa", "fuente": p["source"], "titulo": p["title"], "fecha": p["date"],
        "url": p["url"], "cluster": c, "negativo": c in NEGATIVOS,
        "engagement": {}, "alcance": 0,
        "evidencia": (p.get("evidence") or [""])[0][:400],
    })

# piezas de origen / réplicas del cluster Morena
c_orig = json.load(open(BASE + "crawler_origenes.json"))
FECHAS = {
    "eluniversal.com.mx": "2025-02-26",
    "diariocambio22.mx": "2025-02-26",
    "sonorapresente.com": "2025-02-26",
    "derechadiario.com.ar": "2025-02-22",
    "democratacoahuila.com": "2025-02-22",
    "proceso.com.mx": "2025-02-24",
    "periodicocorreo.com.mx": "2025-03-03",
}
for it in c_orig:
    u = it.get("url") or ""
    md = it.get("markdown") or ""
    if len(md) < 400:
        continue
    dom = re.search(r"https?://(?:www\.)?([^/]+)", u)
    dom = dom.group(1) if dom else ""
    titulo = ""
    m_h1 = re.search(r"^#\s*(.+)$", md, re.M)
    m_link = re.search(r"\[(.+?)\]\(", md)
    if m_h1:
        titulo = m_h1.group(1)
    elif m_link:
        titulo = m_link.group(1)
    else:
        titulo = dom
    c = cluster_of(titulo + " " + md[:600])
    if any(i["url"].rstrip("/") == u.rstrip("/") for i in items):
        continue
    items.append({
        "tipo": "prensa", "fuente": dom.replace("www.", ""), "titulo": titulo.strip()[:160],
        "fecha": FECHAS.get(dom, ""), "url": u, "cluster": c, "negativo": c in NEGATIVOS,
        "engagement": {}, "alcance": 0,
        "evidencia": next((l for l in md.split("\n") if "Delgado" in l and len(l) > 80), "")[:400],
    })

# ---------- 2) Facebook ----------
fb = json.load(open(BASE + "fb_delgado.json"))
for p in fb:
    if HOMONYM.search(p.get("text", "") + " " + p.get("author", "")):
        continue
    c = cluster_of(p["text"], p["date"])
    items.append({
        "tipo": "facebook", "fuente": p["author"], "titulo": p["text"][:160].replace("\n", " "),
        "fecha": p["date"][:10], "url": p["url"], "cluster": c, "negativo": social_negativo(p["text"]),
        "engagement": {"reacciones": p["r"], "comentarios": p["c"], "compartidos": p["s"]},
        "alcance": 0, "evidencia": p["text"][:400],
    })

# ---------- 3) X ----------
tw = json.load(open(BASE + "tweets_sujeto.json"))

def iso_x(s):
    try:
        return datetime.strptime(s, "%a %b %d %H:%M:%S %z %Y").strftime("%Y-%m-%d")
    except Exception:
        return (s or "")[:10]

for t in tw:
    if HOMONYM.search(t.get("text", "")):
        continue
    c = cluster_of(t["text"])
    items.append({
        "tipo": "x", "fuente": "@" + (t["user"] or ""), "titulo": t["text"][:160].replace("\n", " "),
        "fecha": iso_x(t["date"]), "url": t["url"], "cluster": c, "negativo": social_negativo(t["text"]),
        "engagement": {"likes": t["likes"], "retuits": t["rt"], "respuestas": t["replies"]},
        "alcance": int(t.get("views") or 0) if str(t.get("views") or 0).isdigit() else 0, "evidencia": t["text"][:400],
    })

# ---------- 4) YouTube ----------
yt = json.load(open(BASE + "youtube_sujeto.json"))
HOSTIL_VIDEO = re.compile(r"brazo juridico|nexos|acusaci|denuncia por|filtran fotos|narcoabogado|abogados del narco|metidos hasta el cuello", re.I)
for v in yt:
    c = cluster_of(v["title"] + " " + (v.get("channel") or ""))
    if not HOSTIL_VIDEO.search(v["title"] or ""):
        c = "C5_perfil"
    items.append({
        "tipo": "video", "fuente": v["channel"], "titulo": v["title"],
        "fecha": v["date_verified"], "url": v["url"], "cluster": c,
        "negativo": bool(HOSTIL_VIDEO.search(v["title"] or "")), "engagement": {}, "alcance": int(v.get("views") or 0) if str(v.get("views") or 0).isdigit() else 0,
        "evidencia": "",
    })

# ---------- métricas por cluster ----------
def eng_sum(e):
    return sum(v for v in e.values() if isinstance(v, int))

clusters = {}
for c, label in CLUSTER_LABEL.items():
    sub = [i for i in items if i["cluster"] == c]
    if not sub:
        continue
    fechas = sorted(i["fecha"] for i in sub if i["fecha"])
    clusters[c] = {
        "label": label,
        "n_piezas": len(sub),
        "n_prensa": sum(1 for i in sub if i["tipo"] == "prensa"),
        "n_redes": sum(1 for i in sub if i["tipo"] in ("facebook", "x")),
        "n_video": sum(1 for i in sub if i["tipo"] == "video"),
        "medios_unicos": sorted(set(i["fuente"] for i in sub if i["tipo"] == "prensa")),
        "fecha_origen": fechas[0] if fechas else "",
        "fecha_fin": fechas[-1] if fechas else "",
        "engagement_total": sum(eng_sum(i["engagement"]) for i in sub),
        "alcance_video_x": sum(i["alcance"] for i in sub if i["alcance"]),
        "negativo": c in NEGATIVOS,
    }

analisis = {"items": items, "clusters": clusters,
            "totales": {
                "piezas": len(items),
                "negativas": sum(1 for i in items if i["negativo"]),
                "por_tipo": dict(collections.Counter(i["tipo"] for i in items)),
                "por_cluster": dict(collections.Counter(i["cluster"] for i in items)),
            }}
json.dump(analisis, open(BASE + "analisis.json", "w"), ensure_ascii=False, indent=1)

print("TOTAL piezas:", analisis["totales"]["piezas"], "| negativas:", analisis["totales"]["negativas"])
print("por tipo:", analisis["totales"]["por_tipo"])
print()
for c, m in sorted(clusters.items()):
    print(f"{c:22} n={m['n_piezas']:3} (prensa {m['n_prensa']:2}, redes {m['n_redes']:2}, video {m['n_video']:2}) "
          f"eng={m['engagement_total']:6} alc={m['alcance_video_x']:8} | {m['fecha_origen']} → {m['fecha_fin']} | {m['label']}")
    if m["negativo"]:
        print("     medios:", ", ".join(m["medios_unicos"][:12]))
