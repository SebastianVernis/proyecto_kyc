import json, os, urllib.request, urllib.parse

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
tok = ""
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    line = line.strip()
    if line.startswith("APIFY_TOKEN="):
        tok = line.split("=", 1)[1].strip()

ACT = ["apify~facebook-reels-scraper", "apify~facebook-comments-scraper",
       "apify~facebook-posts-scraper", "apify~facebook-ads-scraper"]

def get(url):
    with urllib.request.urlopen(url, timeout=25) as r:
        return json.loads(r.read().decode())

for a in ACT:
    print("=" * 78)
    print(a)
    try:
        d = get(f"https://api.apify.com/v2/acts/{a}?token={tok}")["data"]
        print("  título:", d.get("title"))
        pi = d.get("pricingInfos") or d.get("pricingInfo")
        if pi:
            print("  precio:", json.dumps(pi, ensure_ascii=False)[:600])
    except Exception as e:
        print("  meta err:", str(e)[:120])
    try:
        sch = get(f"https://api.apify.com/v2/acts/{a}/input-schema?token={tok}")
        props = (sch.get("properties") or {}) if isinstance(sch, dict) else {}
        req = sch.get("required") or []
        print(f"  entradas requeridas: {req}")
        for k, v in props.items():
            tipo = v.get("type") or v.get("editor")
            desc = (v.get("description") or "")[:70]
            print(f"    · {k:28} {str(tipo):12} {desc}")
    except Exception as e:
        print("  schema err:", str(e)[:150])
