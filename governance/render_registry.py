"""Gera governance/MODEL_REGISTRY.md a partir de governance/registry.json (rodar depois de train_and_evaluate.py)."""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
reg = json.load(open(os.path.join(H, "registry.json"), encoding="utf-8"))
ORDEM = ["regras_v0.1", "tfidf_logreg_v0.2", "hibrido_v0.3", "mdeberta_lora_v1"]
reg.sort(key=lambda r: ORDEM.index(r["version"]) if r["version"] in ORDEM else 99)
md = ["# Registro de versões do modelo", "", "Gerado de `registry.json` (que é escrito por `src/train_and_evaluate.py`).", "",
      "| Versão | Data | Tipo | Parâmetros | Dados | Limites (REVIEW/BLOCK) | Precision | Recall | F1 | AUC | FPR hard neg. (0,5) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for r in reg:
    m = r["metricas_teste_0_5"]; l = r["limites"]
    md.append(f"| {r['version']} | {r['data']} | {r['tipo']} | {json.dumps(r['parametros'], ensure_ascii=False)} | {r['dados']['versao_dataset']} ({r['dados']['n_treino']} ex. treino, sha {r['dados']['sha256_dataset'][:8]}) | "
              f"{l['review']:.2f} / {l['block']:.2f} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['auc']:.3f} | {r['fpr_hard_negatives']['limite_0.5']:.3f} |")
md += ["", "Métricas no conjunto de teste com limite 0,5. Para métricas nos limites escolhidos veja `reports/comparacao_modelos.md`.",
       "Versão em produção na API: **hibrido_v0.3**. O `mdeberta_lora_v1` foi treinado no Colab (T4) e avaliado, mas a API ainda não o carrega (muitos falsos positivos em hard negatives, ver `governance/RISCOS.md`)."]
open(os.path.join(H, "MODEL_REGISTRY.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
