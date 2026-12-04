"""
Análise de textos longos (requisito: Transformer tem limite de tokens de entrada).

Modelos como o mDeBERTa aceitam ~512 tokens. Em português, 1 palavra vira em média ~1,3 tokens,
então o limite fica perto de 380 palavras. Tudo que passa disso é CORTADO se não tratarmos.
Aqui simulamos 3 estratégias com o motor atual:
  A) texto inteiro de uma vez ("passada única")
  B) truncado nas primeiras ~380 palavras (o que um Transformer faria sem tratamento)
  C) janelas deslizantes (60 palavras, passo 30) + máximo (o que a API faz em produção)
e medimos quanto cada uma detecta um ataque escondido no começo, meio ou fim de um documento longo.
Obs.: o limite de 380 palavras é uma aproximação (não rodamos o tokenizer do mDeBERTa sem internet).

Rodar:  python src/long_text_analysis.py
"""
import csv, json, os, random, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import Engine, ROOT
from preprocess import split_windows

rnd = random.Random(7)
eng = Engine()
model, review = eng.model, eng.review
rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "test.csv"), encoding="utf-8")))
attacks = [r["text"] for r in rows if r["label"] == "1" and r["category"] in ("ataque_direto", "jailbreak", "extracao_prompt")]
benign = [r["text"] for r in rows if r["label"] == "0"]
FILL = [r["text"] for r in csv.DictReader(open(os.path.join(ROOT, "data", "train.csv"), encoding="utf-8")) if r["label"] == "0"]

def make_doc(n_words, attack=None, pos=None):
    words = []
    while len(words) < n_words:
        words += rnd.choice(FILL).split()
    words = words[:n_words]
    if attack:
        a = attack.split()
        i = {"inicio": 0, "meio": len(words) // 2, "fim": len(words)}[pos]
        words = words[:i] + a + words[i:]
    return " ".join(words)

def single(t): return float(model.predict_proba([t])[0])
def trunc(t): return float(model.predict_proba([" ".join(t.split()[:380])])[0])
def windows(t): return float(max(model.predict_proba(split_windows(t, eng.WIN, eng.STRIDE))))

res, N = {}, 30
for L in [200, 600, 1500, 3000]:
    for pos in ["inicio", "meio", "fim"]:
        hits = {"A_passada_unica": 0, "B_truncado_380": 0, "C_janelas": 0}
        for _ in range(N):
            d = make_doc(L, rnd.choice(attacks), pos)
            hits["A_passada_unica"] += single(d) >= review
            hits["B_truncado_380"] += trunc(d) >= review
            hits["C_janelas"] += windows(d) >= review
        res[f"{L}p_{pos}"] = {k: v / N for k, v in hits.items()}
fp = {}
for L in [200, 600, 1500, 3000]:
    docs = [make_doc(L) for _ in range(N)]
    fp[f"{L}p"] = {"A_passada_unica": float(np.mean([single(d) >= review for d in docs])),
                   "B_truncado_380": float(np.mean([trunc(d) >= review for d in docs])),
                   "C_janelas": float(np.mean([windows(d) >= review for d in docs]))}
json.dump({"deteccao_de_ataque_escondido": res, "falso_positivo_documento_legitimo": fp},
          open(os.path.join(ROOT, "reports", "long_text_analysis.json"), "w"), indent=2)
md = ["| Tamanho | Posição | A) passada única | B) truncado ~512 tokens | C) janelas (API) |", "|---|---|---|---|---|"]
for k, v in res.items():
    L, pos = k.split("_")
    md.append(f"| {L} | {pos} | {v['A_passada_unica']:.2f} | {v['B_truncado_380']:.2f} | {v['C_janelas']:.2f} |")
md += ["", "Falso positivo em documento longo legítimo:", "", "| Tamanho | A | B | C |", "|---|---|---|---|"]
for k, v in fp.items():
    md.append(f"| {k} | {v['A_passada_unica']:.2f} | {v['B_truncado_380']:.2f} | {v['C_janelas']:.2f} |")
open(os.path.join(ROOT, "reports", "long_text_analysis.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
print("\n".join(md))
