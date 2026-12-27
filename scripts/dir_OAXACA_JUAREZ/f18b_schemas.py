import json, os, urllib.request

BACKEND = "/mnt/disco2/projects/kyc/proyecto_kyc/backend"
tok = ""
for line in open(os.path.join(BACKEND, ".env"), encoding="utf-8"):
    if line.strip().startswith("APIFY_TOKEN="):
        tok = line.strip().split("=", 1)[1]

def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode())

ACT = ["apify~facebook-reels-scraper", "apify~facebook-comments-scraper",
       "apify~facebook-posts-scraper", "apify~facebook-ads-scraper"]

for a in ACT:
    print("=" * 78); print(a)
    # eventos de cobro
    try:
        d = get(f"https://api.apify.com/v2/acts/{a}?token={tok}")["data"]
        for pi in (d.get("pricingInfos") or []):
            if pi.get("pricingModel") == "PAY_PER_EVENT":
                ev = (pi.get("pricingPerEvent") or {}).get("actorChargeEvents") or {}
                for k, v in ev.items():
                    pr = (v.get("eventTieredPricingUsd") or {}).get("FREE", {}).get("tieredEventPriceUsd")
                    print(f"   evento {k:26} ${pr}  — {(v.get('eventTitle') or '')[:52]}")
    except Exception as e:
        print("   pricing err:", str(e)[:110])
    # input schema del build por defecto
    try:
        b = get(f"https://api.apify.com/v2/acts/{a}/builds?token={tok}")
        builds = b["data"]["items"]
        bid = builds[0]["id"]
        bd = get(f"https://api.apify.com/v2/acts/{a}/builds/{bid}?token={tok}")["data"]
        sch = bd.get("inputSchema")
        if isinstance(sch, str):
            sch = json.loads(sch)
        props = (sch or {}).get("properties") or {}
        print("   entradas:", list(props)[:18])
        for k in list(props)[:18]:
            v = props[k] or {}
            print(f"     · {k:26} {str(v.get('type') or v.get('editor'))[:10]:11} {(v.get('description') or '')[:64]}")
    except Exception as e:
        print("   build err:", str(e)[:160])
