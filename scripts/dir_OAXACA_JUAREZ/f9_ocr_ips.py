#!/usr/bin/env python3
"""
f9_ocr_ips.py — OCR de las 28 capturas y extraccion de TODAS las direcciones IP.
Guarda: ocr/<imagen>.txt , f9_ips.json (candidatas con contexto), f9_ocr_all.txt
"""
import os, re, json, subprocess, hashlib, collections, time

SRC = "/tmp/wa2"
HERE = os.path.dirname(os.path.abspath(__file__)) or "."
TXT  = os.path.join(HERE, "ocr"); os.makedirs(TXT, exist_ok=True)

# ---------- 1. dedupe por md5 ----------
files = sorted(f for f in os.listdir(SRC) if f.lower().endswith(".jpeg"))
seen, unicos = {}, []
for f in files:
    h = hashlib.md5(open(os.path.join(SRC, f), "rb").read()).hexdigest()
    if h in seen: print(f"  dup: {f}  ==  {seen[h]}")
    else: seen[h] = f; unicos.append(f)
print(f"archivos: {len(files)} -> unicos: {len(unicos)}")

# ---------- 2. OCR ----------
t0 = time.time()
for i, f in enumerate(unicos):
    out = os.path.join(TXT, f.replace(".jpeg", "") + ".txt")
    if not os.path.exists(out):
        subprocess.run(["tesseract", os.path.join(SRC, f), out[:-4], "-l", "spa+eng", "--psm", "3"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if (i + 1) % 7 == 0: print(f"   OCR {i+1}/{len(unicos)}  ({time.time()-t0:.0f}s)")
print(f"OCR terminado en {time.time()-t0:.0f}s")

# ---------- 3. extraccion de IP ----------
IP_RE = re.compile(r"(?<![\d.])(\d{1,3})[.\-:,;\s]{1,2}(\d{1,3})[.\-:,;\s]{1,2}(\d{1,3})[.\-:,;\s]{1,2}(\d{1,3})(?![\d.])")
COORD_RE = re.compile(r"-?9\d\.\d{4,}")

cands = collections.defaultdict(list)
for f in unicos:
    txt = open(os.path.join(TXT, f.replace(".jpeg", "") + ".txt"), encoding="utf-8", errors="replace").read()
    lines = txt.splitlines()
    for ln in lines:
        if COORD_RE.search(ln):     # linea de coordenadas -> no es IP
            continue
        for m in IP_RE.finditer(ln):
            oct_txt = [m.group(i) for i in (1,2,3,4)]
            try: octs = [int(x) for x in oct_txt]
            except ValueError: continue
            if any(o > 255 for o in octs): continue
            ip = ".".join(str(o) for o in octs)
            cands[ip].append({"imagen": f, "linea": ln.strip()[:120], "crudo": m.group(0)})

# ---------- 4. informe ----------
R = {"archivos": len(files), "unicos": len(unicos), "candidatas": len(cands),
     "ips": {k: {"n": len(v), "apariciones": v} for k, v in sorted(cands.items(),
             key=lambda x: -len(x[1]))}}
json.dump(R, open(os.path.join(HERE, "f9_ips.json"), "w"), ensure_ascii=False, indent=1)

print(f"\n=== CANDIDATAS A IP ({len(cands)}) ===")
for ip, ap in sorted(cands.items(), key=lambda x: -len(x[1])):
    ctx = ap[0]["linea"]
    print(f"  {ip:18} x{len(ap):<3} | {ctx[:74]}")
