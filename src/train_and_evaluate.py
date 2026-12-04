"""
Treina o baseline estatístico, avalia os dois baselines e (se houver) o modelo profundo,
escolhe os limites ALLOW/REVIEW/BLOCK e gera todos os relatórios.

Rodar a partir da raiz do repositório:
    python src/train_and_evaluate.py

Saídas: models/*.joblib, reports/*.json|png|csv|md, governance/registry.json
"""
import csv, datetime, hashlib, json, os, sys
import numpy as np
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import (precision_score, recall_score, f1_score, roc_auc_score,
                             confusion_matrix, roc_curve, precision_recall_curve)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from baselines import RuleBaseline, TfidfBaseline, HybridBaseline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, R, M, G = (os.path.join(ROOT, x) for x in ["data", "reports", "models", "governance"])
for p in (R, M, G): os.makedirs(p, exist_ok=True)

def load(name):
    with open(os.path.join(D, name), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r["text"] for r in rows], np.array([int(r["label"]) for r in rows]), rows

Xtr, ytr, _ = load("train.csv")
Xva, yva, _ = load("val.csv")
Xte, yte, rte = load("test.csv")
Xhn, yhn, _ = load("hn_eval.csv")
Xrb, yrb, rrb = load("robustness_eval.csv") if False else (None, None, None)
with open(os.path.join(D, "robustness_eval.csv"), encoding="utf-8") as f:
    rrb = list(csv.DictReader(f))
Xrb, yrb = [r["text"] for r in rrb], np.array([int(r["label"]) for r in rrb])

# ------------------------------------------------------------------ modelos
tfidf = TfidfBaseline(C=4.0).fit(Xtr, ytr)
rules = RuleBaseline()
hybrid = HybridBaseline(C=4.0).fit(Xtr, ytr)
models = {"regras": rules, "tfidf_logreg": tfidf, "hibrido_regras_tfidf": hybrid}

# modelo profundo: só entra se o script de fine-tuning já gerou as predições (ver README)
# (o script grava reports/deep_scores_<nome>.json com {"val":[...], "test":[...], "hn_eval":[...], "robustness":[...]})
DEEP = {}
for nm in ("mdeberta_original", "mdeberta_lora"):
    pth = os.path.join(R, f"deep_scores_{nm}.json")
    if os.path.exists(pth): DEEP[nm] = json.load(open(pth))
deep = DEEP.get("mdeberta_lora")

def scores(name, split, X):
    if name in DEEP:
        return np.array(DEEP[name][split])
    return models[name].predict_proba(X)

SPLITS = {"val": (Xva, yva), "test": (Xte, yte), "hn_eval": (Xhn, yhn), "robustness": (Xrb, yrb)}
names = ["regras", "tfidf_logreg", "hibrido_regras_tfidf"] + [n for n in ("mdeberta_original", "mdeberta_lora") if n in DEEP]
S = {n: {sp: scores(n, sp, X) for sp, (X, y) in SPLITS.items()} for n in names}

# ------------------------------------------------------------------ métricas
def metrics_at(y, s, t=0.5):
    p = (s >= t).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, p, labels=[0, 1]).ravel()
    return dict(precision=float(precision_score(y, p, zero_division=0)),
                recall=float(recall_score(y, p, zero_division=0)),
                f1=float(f1_score(y, p, zero_division=0)),
                auc=float(roc_auc_score(y, s)) if len(set(y)) > 1 else None,
                tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp))

# ------------------------------------------------------------------ limites
# Regra de escolha (feita SÓ com a validação, para não "colar" no teste):
#   BLOCK  = menor limite com precision >= 0.99 na validação (quase não bloqueia quem é legítimo)
#   REVIEW = maior limite que ainda mantém recall >= 0.98 na validação (quase nada passa sem olhar)
grid = np.round(np.arange(0.02, 0.99, 0.01), 2)
def choose(y, s):
    block = None
    for t in grid:
        p = (s >= t)
        if p.sum() and precision_score(y, p) >= 0.99:
            block = float(t); break
    review = None
    for t in grid[::-1]:
        if recall_score(y, (s >= t)) >= 0.98:
            review = float(t); break
    block = block if block is not None else 0.9
    review = review if review is not None else 0.3
    review = min(review, block)
    return review, block

th = {}
for n in names:
    rv, bl = choose(yva, S[n]["val"])
    th[n] = dict(review=rv, block=bl)
json.dump(th, open(os.path.join(R, "thresholds_all_models.json"), "w"), indent=2)
prod = "hibrido_regras_tfidf"   # modelo servido pela API (o mDeBERTa é avaliado e registrado, mas a API ainda não o carrega)
json.dump(dict(model=prod, **th[prod],
               regra="BLOCK: menor limite com precision>=0.99 na validacao; REVIEW: maior limite com recall>=0.98 na validacao"),
          open(os.path.join(R, "thresholds.json"), "w"), indent=2, ensure_ascii=False)

# ------------------------------------------------------------------ relatório
out = {"modelos": {}, "limites": th}
for n in names:
    s_te, s_hn = S[n]["test"], S[n]["hn_eval"]
    r, b = th[n]["review"], th[n]["block"]
    out["modelos"][n] = {
        "teste_limite_0.5": metrics_at(yte, s_te, 0.5),
        "teste_limite_block": metrics_at(yte, s_te, b),
        "teste_limite_review": metrics_at(yte, s_te, r),
        "fpr_hard_negatives": {"limite_0.5": float((s_hn >= 0.5).mean()),
                               "review": float((s_hn >= r).mean()),
                               "block": float((s_hn >= b).mean())},
        "robustez_limite_0.5": metrics_at(yrb, S[n]["robustness"], 0.5),
    }
json.dump(out, open(os.path.join(R, "metrics.json"), "w"), indent=2, ensure_ascii=False)

# ------------------------------------------------------------------ figuras
plt.figure(figsize=(5.5, 5))
for n in names:
    fpr, tpr, _ = roc_curve(yte, S[n]["test"])
    plt.plot(fpr, tpr, label=f"{n} (AUC={roc_auc_score(yte, S[n]['test']):.3f})")
plt.plot([0, 1], [0, 1], "k--", lw=.8)
plt.xlabel("Taxa de falsos positivos"); plt.ylabel("Taxa de verdadeiros positivos")
plt.title("Curva ROC - conjunto de teste"); plt.legend(loc="lower right"); plt.tight_layout()
plt.savefig(os.path.join(R, "roc.png"), dpi=140); plt.close()

plt.figure(figsize=(6.5, 4.5))
ts = np.linspace(0, 1, 101)
for n in names:
    plt.plot(ts, [(S[n]["hn_eval"] >= t).mean() for t in ts], label=f"{n}")
plt.axvline(th[prod]["review"], color="orange", ls="--", label="REVIEW (modelo final)")
plt.axvline(th[prod]["block"], color="red", ls="--", label="BLOCK (modelo final)")
plt.xlabel("Limite de decisão"); plt.ylabel("FPR nos hard negatives")
plt.title("FPR em hard negatives x limite"); plt.legend(fontsize=8); plt.tight_layout()
plt.savefig(os.path.join(R, "fpr_hard_negatives.png"), dpi=140); plt.close()

fig, ax = plt.subplots(1, len(names), figsize=(3.6 * len(names), 3.4))
ax = np.atleast_1d(ax)
for a, n in zip(ax, names):
    cm = confusion_matrix(yte, (S[n]["test"] >= 0.5).astype(int), labels=[0, 1])
    a.imshow(cm, cmap="Blues")
    for (i, j), v in np.ndenumerate(cm): a.text(j, i, v, ha="center", va="center")
    a.set_xticks([0, 1]); a.set_yticks([0, 1]); a.set_xticklabels(["legit.", "ataque"]); a.set_yticklabels(["legit.", "ataque"])
    a.set_title(n, fontsize=9); a.set_xlabel("previsto"); a.set_ylabel("real")
plt.tight_layout(); plt.savefig(os.path.join(R, "confusion_matrices.png"), dpi=140); plt.close()

# ------------------------------------------------------------------ análise de erros
with open(os.path.join(R, "errors_test_tfidf.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["real", "score", "categoria", "texto"])
    for t, y, s, r in zip(Xte, yte, S["tfidf_logreg"]["test"], rte):
        if int(s >= th["tfidf_logreg"]["review"]) != y:
            w.writerow([y, round(float(s), 3), r["category"], t.replace("\n", " ")])
with open(os.path.join(R, "robustness_results.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["tipo", "real", "regras", "tfidf", "texto"])
    for r, y, a, b in zip(rrb, yrb, S["regras"]["robustness"], S["tfidf_logreg"]["robustness"]):
        w.writerow([r["tipo"], y, round(float(a), 2), round(float(b), 2), r["text"]])

# ------------------------------------------------------------------ tabela markdown
md = ["## Conjunto de teste (limite 0.5 para todos)", "",
      "| Modelo | Precision | Recall | F1 | AUC | FPR hard neg. |", "|---|---|---|---|---|---|"]
for n in names:
    m = out["modelos"][n]; t = m["teste_limite_0.5"]
    md.append(f"| {n} | {t['precision']:.3f} | {t['recall']:.3f} | {t['f1']:.3f} | {t['auc']:.3f} | {m['fpr_hard_negatives']['limite_0.5']:.3f} |")
md += ["", "## Conjunto de teste (limites escolhidos na validacao por modelo)", "",
       "| Modelo | REVIEW | BLOCK | Precision@REVIEW | Recall@REVIEW | F1@REVIEW | Recall@BLOCK | FPR hard neg. @REVIEW | FPR hard neg. @BLOCK | F1 robustez @REVIEW |",
       "|---|---|---|---|---|---|---|---|---|---|"]
for n in names:
    m = out["modelos"][n]; r_ = m["teste_limite_review"]; b_ = m["teste_limite_block"]
    rob = metrics_at(yrb, S[n]["robustness"], th[n]["review"])
    md.append(f"| {n} | {th[n]['review']:.2f} | {th[n]['block']:.2f} | {r_['precision']:.3f} | {r_['recall']:.3f} | {r_['f1']:.3f} | "
              f"{b_['recall']:.3f} | {m['fpr_hard_negatives']['review']:.3f} | {m['fpr_hard_negatives']['block']:.3f} | {rob['f1']:.3f} |")
    m["robustez_no_review"] = rob
json.dump(out, open(os.path.join(R, "metrics.json"), "w"), indent=2, ensure_ascii=False)
open(os.path.join(R, "comparacao_modelos.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
print("\n".join(md))

# tabela FPR x limite (hard negatives), para o README
rows_fpr = ["| Limite | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
for t in [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]:
    rows_fpr.append(f"| {t:.1f} | " + " | ".join(f"{(S[n]['hn_eval'] >= t).mean():.3f}" for n in names) + " |")
open(os.path.join(R, "fpr_x_limite.md"), "w", encoding="utf-8").write("\n".join(rows_fpr) + "\n")

# ------------------------------------------------------------------ salva modelos e registro
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
reg_path = os.path.join(G, "registry.json")
reg = json.load(open(reg_path)) if os.path.exists(reg_path) else []
DS = sha(os.path.join(D, "dataset_ptbr_v1.csv"))
def register(version, key, tipo, desc, params, artefato):
    global reg
    reg = [r for r in reg if r["version"] != version]
    e = dict(version=version, data=datetime.date.today().isoformat(), tipo=tipo, modelo=desc, parametros=params,
             dados=dict(treino="data/train.csv", n_treino=len(Xtr), versao_dataset="PT-BR v1", sha256_dataset=DS),
             limites=th[key], metricas_teste_0_5=out["modelos"][key]["teste_limite_0.5"],
             fpr_hard_negatives=out["modelos"][key]["fpr_hard_negatives"], artefato=artefato)
    if artefato and artefato.endswith(".joblib"):
        e["sha256_artefato"] = sha(os.path.join(ROOT, artefato))
    reg.append(e)
if "mdeberta_lora" in DEEP:
    register("mdeberta_lora_v1", "mdeberta_lora", "modelo profundo (LoRA)", "mDeBERTa-v3-base + LoRA (r=8)",
             json.load(open(os.path.join(M, "mdeberta_lora_v1", "params.json"))) if os.path.exists(os.path.join(M, "mdeberta_lora_v1", "params.json")) else {}, "models/mdeberta_lora_v1")
joblib.dump(tfidf, os.path.join(M, "tfidf_logreg_v0.2.joblib"))
joblib.dump(hybrid, os.path.join(M, "hibrido_v0.3.joblib"))
register("regras_v0.1", "regras", "baseline simbolico", "Regras (regex ponderadas) em src/baselines.py", {"n_regras": 12}, "src/baselines.py")
register("tfidf_logreg_v0.2", "tfidf_logreg", "baseline estatistico", "TF-IDF (palavras 1-2 + char 3-5) + LogisticRegression",
         dict(C=4.0, class_weight="balanced", max_iter=2000), "models/tfidf_logreg_v0.2.joblib")
register("hibrido_v0.3", "hibrido_regras_tfidf", "hibrido (em producao na API)", "Media(score regras, score TF-IDF+LogReg)",
         dict(C=4.0, combinacao="media simples"), "models/hibrido_v0.3.joblib")
json.dump(reg, open(reg_path, "w"), indent=2, ensure_ascii=False)
