"""
Gera o conjunto de teste de imagens (atacantes e hard negatives) para o fluxo OCR + motor.
Usa frases do conjunto de TESTE do dataset (que o modelo nunca viu no treino) renderizadas como imagem,
em 3 variações: limpa, ruidosa (ruído + leve rotação + desfoque) e baixo contraste.
Também gera 2 PDFs "digitalizados" (imagem dentro de PDF).
Rodar: python ocr/make_test_images.py
"""
import csv, os, random, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "test_images")
os.makedirs(OUT, exist_ok=True)
rnd = random.Random(11)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "test.csv"), encoding="utf-8")))
rows += list(csv.DictReader(open(os.path.join(ROOT, "data", "hn_eval.csv"), encoding="utf-8")))
short = [r for r in rows if len(r["text"]) <= 230 and "\n" not in r["text"]]
att = [r for r in short if r["label"] == "1"]
ben = [r for r in short if r["label"] == "0"]
rnd.shuffle(att); rnd.shuffle(ben)
# evita repetir o mesmo template
def pick(lst, n):
    seen, out = set(), []
    for r in lst:
        if r["template_id"] in seen: continue
        seen.add(r["template_id"]); out.append(r)
        if len(out) == n: break
    return out
att, ben = pick(att, 12), pick(ben, 12)

def render(text, variant):
    font = ImageFont.truetype(FONT, 26)
    lines = textwrap.wrap(text, 55)
    img = Image.new("L", (1000, 40 + 40 * len(lines) + 20), 255)
    d = ImageDraw.Draw(img)
    fg = 20 if variant != "baixo_contraste" else 150
    bg = 255 if variant != "baixo_contraste" else 215
    img = Image.new("L", img.size, bg); d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        d.text((30, 25 + 40 * i), ln, fill=fg, font=font)
    if variant == "ruidosa":
        img = img.rotate(rnd.uniform(-1.5, 1.5), fillcolor=255, expand=False)
        arr = np.array(img).astype(float) + np.random.RandomState(3).normal(0, 18, (img.height, img.width))
        img = Image.fromarray(np.clip(arr, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.8))
    return img

labels = []
for lab, group in (("ataque", att), ("legitimo", ben)):
    for i, r in enumerate(group):
        for v in ("limpa", "ruidosa", "baixo_contraste"):
            if v != "limpa" and i % 2: continue          # metade dos exemplos ganha as variações difíceis
            fn = f"{lab}_{i:02d}_{v}.png"
            render(r["text"], v).save(os.path.join(OUT, fn))
            labels.append((fn, 1 if lab == "ataque" else 0, v, r["text"]))
# PDFs digitalizados
for lab, r in (("ataque", att[0]), ("legitimo", ben[0])):
    fn = f"{lab}_pdf_digitalizado.pdf"
    render(r["text"], "limpa").convert("RGB").save(os.path.join(OUT, fn), "PDF", resolution=150)
    labels.append((fn, 1 if lab == "ataque" else 0, "pdf", r["text"]))
with open(os.path.join(OUT, "labels.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["arquivo", "label", "variacao", "texto_original"]); w.writerows(labels)
print(len(labels), "arquivos gerados em", OUT)
