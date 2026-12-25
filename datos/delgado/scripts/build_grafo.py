#!/usr/bin/env python3
"""Grafo de contagio y replicación: paneles por cluster con origen → medios → redes,
más una línea de tiempo de las menciones negativas. Salida: grafo_contagio.png
Reglas de maquetación:
- ventana temporal = desde el origen hasta el percentil 90 de las piezas del cluster;
  los rezagos posteriores NO entran al panel (van al panel D).
- nodos de un mismo (tipo, fecha) se acomodan en rejilla 4 columnas para no crecer sin tope.
- etiqueta del origen desplazada sobre el nodo, con fondo blanco.
"""
import json, re, datetime, itertools
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import networkx as nx

BASE = "/mnt/disco2/projects/kyc/proyecto_kyc/datos/delgado/"
A = json.load(open(BASE + "analisis.json"))
items = A["items"]

COL = {"prensa": "#1d4ed8", "facebook": "#ea580c", "x": "#0f766e", "video": "#b91c1c", "origen": "#111827"}
BAND = {"prensa": 3.1, "facebook": -0.7, "x": -3.5, "video": 0.0}
STEP_Y, COLS, STEP_X = 0.30, 3, 0.055

def d(s):
    return datetime.date.fromisoformat(s[:10])

def short(txt, n=24):
    txt = re.sub(r"\s+", " ", txt or "").strip()
    return txt if len(txt) <= n else txt[: n - 1] + "…"

ORIGENES = {
    "C1_morena": ("Anabel Hernández: «abogados de Sheinbaum\ndefenderán a El Mayo» (Narcosistema)", "2025-02-21"),
    "C2_narcoabogados": ("Perfil de El Universal:\n«brazo jurídico de El Mayo»", "2025-02-23"),
    "C4_92traslados": ("Infobae: «el secuestro del Mayo\nabrió la puerta a 92 narcos»", "2026-12-01"),
}

def build_edges(sub, origen_label):
    prensa = [i for i in sub if i["tipo"] == "prensa"]
    redes = [i for i in sub if i["tipo"] in ("facebook", "x")]
    edges = [(origen_label, p["fuente"] + "|" + p["url"][-26:]) for p in prensa]
    for r in redes:
        toks = set(re.findall(r"[a-záéíóúñ]{5,}", (r["titulo"] or "").lower()))
        best, score = None, 0
        for p in prensa:
            pt = set(re.findall(r"[a-záéíóúñ]{5,}", (p["titulo"] or "").lower()))
            s = len(toks & pt)
            if s > score:
                best, score = p, s
        if best and score >= 3:
            edges.append((best["fuente"] + "|" + best["url"][-26:], r["fuente"] + "|" + r["url"][-26:]))
        else:
            edges.append((origen_label, r["fuente"] + "|" + r["url"][-26:]))
    return edges

def panel(ax, cluster, titulo):
    if cluster not in ORIGENES:
        return
    olab, odate = ORIGENES[cluster]
    f0 = d(odate)
    fechas_i = sorted(d(i["fecha"]) for i in items
                      if i["cluster"] == cluster and i["negativo"] and i["fecha"])
    if not fechas_i:
        return
    p90 = fechas_i[int(len(fechas_i) * 0.9) - 1]
    f1 = max(p90, f0 + datetime.timedelta(days=3))
    span = max((f1 - f0).days, 1)
    sub = [i for i in items if i["cluster"] == cluster and i["negativo"]
           and i["fecha"] and d(i["fecha"]) <= f1]
    n_fuera = sum(1 for i in items if i["cluster"] == cluster and i["negativo"]
                  and i["fecha"] and d(i["fecha"]) > f1)

    G = nx.DiGraph()
    G.add_node(olab)
    pos = {olab: (0.0, 0.0)}
    meta = {olab: ("origen", None)}
    used = {}
    for i in sub:
        key = i["fuente"] + "|" + i["url"][-26:]
        G.add_node(key)
        k = used.get((i["tipo"], i["fecha"]), 0)
        used[(i["tipo"], i["fecha"])] = k + 1
        x = (d(i["fecha"]) - f0).days / span + (k % COLS) * STEP_X
        y = BAND.get(i["tipo"], 0.0) + (k // COLS) * STEP_Y
        pos[key] = (min(x, 1.03), y)
        meta[key] = (i["tipo"], i)
    for e in build_edges(sub, olab):
        G.add_edge(*e)

    for n, (tipo, m) in meta.items():
        if tipo == "origen":
            nx.draw_networkx_nodes(G, pos, nodelist=[n], node_size=1300, node_color=COL["origen"],
                                   node_shape="s", ax=ax, edgecolors="white", linewidths=1.5)
        else:
            eng = sum(v for v in m["engagement"].values() if isinstance(v, int)) + (m["alcance"] or 0) / 50
            size = 300 + min(850, eng * 1.5)
            nx.draw_networkx_nodes(G, pos, nodelist=[n], node_size=size, node_color=COL[tipo],
                                   ax=ax, alpha=0.93, edgecolors="white", linewidths=0.7)
    nx.draw_networkx_edges(G, pos, ax=ax, arrows=True, arrowstyle="-|>", arrowsize=8,
                           edge_color="#94a3b8", width=0.7, alpha=0.7,
                           connectionstyle="arc3,rad=0.05")
    # se etiquetan TODOS los medios + las 10 piezas de redes con más interacción;
    # el resto queda como punto (el anexo del informe lista cada enlace)
    def engagement(m):
        return sum(v for v in m["engagement"].values() if isinstance(v, int)) + (m["alcance"] or 0) / 100
    redes_meta = [(n, m) for n, (t, m) in meta.items() if t in ("facebook", "x")]
    top_redes = {n for n, _ in sorted(redes_meta, key=lambda x: -engagement(x[1]))[:10]}
    piece_labels = {}
    for n, (t, m) in meta.items():
        if t == "origen":
            continue
        if t == "prensa" or n in top_redes:
            piece_labels[n] = short(n.split("|")[0], 22)
    texts = nx.draw_networkx_labels(G, pos, piece_labels, ax=ax, font_size=6.6, font_color="#0f172a")
    from adjustText import adjust_text
    xs = [pos[n][0] for n in piece_labels]
    ys = [pos[n][1] for n in piece_labels]
    adjust_text(list(texts.values()), x=xs, y=ys, ax=ax,
                force_text=(0.4, 0.5), force_points=(0.25, 0.45),
                expand_text=(1.15, 1.25), expand_points=(1.3, 1.4),
                arrowprops=dict(arrowstyle="-", color="#94a3b8", lw=0.5, shrinkA=1, shrinkB=3),
                only_move={"text": "xy"}, lim=80)
    ox, oy = pos[olab]
    ax.text(ox, oy + 1.15, olab, fontsize=7.2, ha="center", va="bottom", fontweight="bold",
            color="#111827", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cbd5e1", lw=0.6))

    ax.set_title(titulo + (f"  ·  +{n_fuera} rezago(s) posteriores en el panel D" if n_fuera else ""),
                 fontsize=10.5, fontweight="bold", loc="left", pad=8)
    ax.set_xlim(-0.06, 1.14)
    ax.set_ylim(-5.7, 6.2)
    ticks = [0, 0.25, 0.5, 0.75, 1.0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([(f0 + datetime.timedelta(days=int(span * t))).strftime("%d/%m/%y") for t in ticks], fontsize=7.5)
    ax.set_yticks([])
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="x", linestyle=":", alpha=0.4)

fig = plt.figure(figsize=(17.5, 16.0), dpi=140)
fig.suptitle("Grafo de contagio y replicación — menciones negativas de Juan Manuel Delgado González\n"
             "(asesor legal de Ismael «El Mayo» Zambada). Cada panel traza origen → medios → redes. "
             "Tamaño del nodo ∝ interacción; azul = prensa, naranja = Facebook, verde = X.",
             fontsize=11.5, y=0.985)

gs = fig.add_gridspec(3, 2, hspace=0.40, wspace=0.14, left=0.05, right=0.97, top=0.92, bottom=0.06)
ax1 = fig.add_subplot(gs[0, :])
panel(ax1, "C1_morena", "A. «Vínculos con Morena y Sheinbaum» — oleada del 21–27 feb 2025 (48 piezas: 14 de prensa, 34 de redes)")
ax2 = fig.add_subplot(gs[1, 0])
panel(ax2, "C2_narcoabogados", "B. «Brazo jurídico / abogados del narco» (12 piezas)")
ax3 = fig.add_subplot(gs[1, 1])
panel(ax3, "C4_92traslados", "C. «Secuestro → 92 traslados a EE.UU.» — 1 dic 2026")

ax4 = fig.add_subplot(gs[2, :])
negs = [i for i in items if i["negativo"] and i["fecha"] and re.match(r"\d{4}-\d{2}-\d{2}$", i["fecha"])]
cmap = {"C1_morena": "#ea580c", "C2_narcoabogados": "#1d4ed8", "C4_92traslados": "#b91c1c"}
ylab = {"C1_morena": "C1 Morena", "C2_narcoabogados": "C2 Narcoabogados", "C4_92traslados": "C4 92 traslados"}
for c, col in cmap.items():
    grp = [i for i in negs if i["cluster"] == c]
    xs = [d(i["fecha"]) for i in grp]
    base_y = list(cmap).index(c)
    ys, prev, k = [], None, 0
    for x in xs:
        k = 0 if x != prev else k + 1
        ys.append(base_y + ([-0.17, -0.085, 0.0, 0.085, 0.17][k % 5] if k else 0.0))
        prev = x
    ss = [26 + min(150, sum(v for v in i["engagement"].values() if isinstance(v, int)) * 3
                   + (i["alcance"] or 0) / 200) for i in grp]
    ax4.scatter(xs, ys, s=ss, c=col, alpha=0.7, edgecolors="white", linewidths=0.6, label=ylab[c])
ax4.set_yticks(range(len(cmap)))
ax4.set_yticklabels(list(ylab.values()), fontsize=8.5)
ax4.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
ax4.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
ax4.set_title("D. Línea de tiempo de las menciones negativas detectadas (tamaño ∝ interacción + alcance)",
              fontsize=10.5, fontweight="bold", loc="left", pad=8)
ax4.legend(fontsize=8.5, loc="upper right", framealpha=0.9)
ax4.grid(axis="x", linestyle=":", alpha=0.4)
for sp in ("top", "right", "left"):
    ax4.spines[sp].set_visible(False)
ax4.set_ylim(-0.7, 2.7)

out = BASE + "grafo_contagio.png"
fig.savefig(out, bbox_inches="tight", facecolor="white")
print("guardado:", out)
