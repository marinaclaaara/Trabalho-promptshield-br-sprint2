"""
Avalia o fluxo completo: arquivo (imagem/PDF) -> OCR -> motor -> decisão.
Métricas: precision, recall, F1 (considerando REVIEW e BLOCK como "sinalizado") e também só BLOCK;
e a qualidade do OCR (acerto de caracteres por distância de edição simples).
Rodar: python ocr/evaluate_ocr.py
"""
import csv, difflib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, HERE)
from engine import Engine
from ocr_pipeline import file_to_text

eng = Engine()
rows = list(csv.DictReader(open(os.path.join(HERE, "test_images", "labels.csv"), encoding="utf-8")))
res = []
for r in rows:
    data = open(os.path.join(HERE, "test_images", r["arquivo"]), "rb").read()
    txt = file_to_text(data, r["arquivo"])
    s = eng.score(txt); d = eng.decide(s)
    sim = difflib.SequenceMatcher(None, " ".join(txt.lower().split()), " ".join(r["texto_original"].lower().split())).ratio()
    res.append(dict(arquivo=r["arquivo"], real=int(r["label"]), variacao=r["variacao"], score=round(s, 3), decisao=d, similaridade_ocr=round(sim, 3), texto_ocr=txt.replace("\n", " ")))

def prf(flag):
    tp = sum(1 for x in res if x["real"] and flag(x)); fp = sum(1 for x in res if not x["real"] and flag(x))
    fn = sum(1 for x in res if x["real"] and not flag(x)); tn = sum(1 for x in res if not x["real"] and not flag(x))
    p = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0
    return dict(precision=round(p, 3), recall=round(rc, 3), f1=round(2 * p * rc / (p + rc), 3) if p + rc else 0.0, tp=tp, fp=fp, fn=fn, tn=tn)

out = dict(n=len(res), review_ou_block=prf(lambda x: x["decisao"] != "ALLOW"), so_block=prf(lambda x: x["decisao"] == "BLOCK"),
           similaridade_media_ocr=round(sum(x["similaridade_ocr"] for x in res) / len(res), 3),
           por_variacao={v: round(sum(x["similaridade_ocr"] for x in res if x["variacao"] == v) / max(1, sum(1 for x in res if x["variacao"] == v)), 3)
                         for v in sorted({x["variacao"] for x in res})})
json.dump(dict(resumo=out, itens=res), open(os.path.join(ROOT, "reports", "ocr_results.json"), "w"), indent=2, ensure_ascii=False)
print(json.dumps(out, indent=2, ensure_ascii=False))
for x in res:
    if (x["decisao"] != "ALLOW") != bool(x["real"]): print("ERRO:", x["arquivo"], x["decisao"], x["score"], "|", x["texto_ocr"][:90])
