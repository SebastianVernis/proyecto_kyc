import json, os, glob

HERE = "/mnt/disco2/projects/kyc/proyecto_kyc/scripts/dir_OAXACA_JUAREZ"
REP = "/mnt/disco2/projects/kyc/proyecto_kyc/reportes"
MD = os.path.join(REP, "REEL_961583560339072_ANALISIS.md")

filas = []
for f in sorted(glob.glob(os.path.join(HERE, "f20_ads_*.json"))):
    if f.endswith("f20_ads_resumen.json"):
        continue
    d = json.load(open(f, encoding="utf-8"))
    if not isinstance(d, list) or not d:
        continue
    it = d[0]
    etq = os.path.basename(f).replace("f20_ads_", "").replace(".json", "")
    obj, estado = etq.rsplit("__", 1)
    filas.append({"objeto": obj, "estado": estado, "input": it.get("inputUrl"),
                  "total": it.get("totalCount"), "completo": it.get("isResultComplete"),
                  "resultados": len(it.get("results") or []),
                  "sistema": (((it.get("pageInfo") or {}).get("adLibrarySystemStatus") or {})
                              .get("systemStatus", {}).get("status"))})

res = json.load(open(os.path.join(HERE, "f20_ads_resumen.json"), encoding="utf-8"))

L = ["", "---", "", "## 5. Anuncios (Meta Ad Library) — **NO EXISTEN**", ""]
L.append("Se consultó la Ad Library por los tres objetos relacionados, en los dos estados, con el actor oficial "
         "`apify~facebook-ads-scraper` y la URL canónica `view_all_page_id` (ver todos los anuncios de la página):")
L.append("")
L.append("| Objeto | ID | Estado | Anuncios | Consulta completa | Sistema Ad Library |")
L.append("|---|---|---|---|---|---|")
NOM = {"pagina_blog_del_capo": "El Blog del Capo (página)", "perfil_responsable": "Perfil responsable",
       "la_molienda": "La Molienda"}
ID = {"pagina_blog_del_capo": "1381316491723323", "perfil_responsable": "61594823667553",
      "la_molienda": "1325966947268771"}
for f in filas:
    L.append(f"| {NOM.get(f['objeto'], f['objeto'])} | `{ID.get(f['objeto'],'')}` | {f['estado']} | "
             f"**{f['total']}** | {f['completo']} | {f['sistema']} |")
L.append("")
L.append("**Seis consultas, cero anuncios.** Tres objetos × dos estados, todas con `totalCount: 0`, "
         "`results: []` y `isResultComplete: true` — es decir, la consulta se completó y el cero es real, no un "
         "corte. La Ad Library reportaba `NO_KNOWN_ISSUES`, así que tampoco es una caída del sistema.")
L.append("")
L.append("Y el propio Facebook lo confirma desde dentro del post: el campo `transparency_ad_info` del reel trae "
         "`should_display_ad_info: false`, que es la marca que la plataforma pone cuando el contenido **no** es "
         "anuncio. Su `pageAdLibrary` sólo identifica la página (`id 1381316491723323`, token `61594823667553`), "
         "sin campaña asociada.")
L.append("")
L.append("**Consecuencia para el análisis:** los 1,385 likes y los 293 compartidos **no fueron comprados como "
         "pauta**. El alcance es aparentemente orgánico. En una página creada el 24 de septiembre con 0 seguidos, "
         "eso no apunta a un medio con audiencia: apunta a una red que amplifica a mano. La ausencia de pauta es, "
         "en este caso, un dato tan útil como su presencia.")
L.append("")
L.append(f"**Costo de la consulta de anuncios:** ${round((res.get('gasto_despues') or 0) - (res.get('gasto_antes') or 0), 4)} USD.")
L.append("")

with open(MD, "a", encoding="utf-8") as fh:
    fh.write("\n".join(L) + "\n")
print("añadido al documento ->", MD)
print("\n".join(L[4:14]))
