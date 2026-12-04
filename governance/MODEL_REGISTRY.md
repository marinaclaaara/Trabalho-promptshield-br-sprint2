# Registro de versões do modelo

Gerado de `registry.json` (que é escrito por `src/train_and_evaluate.py`).

| Versão | Data | Tipo | Parâmetros | Dados | Limites (REVIEW/BLOCK) | Precision | Recall | F1 | AUC | FPR hard neg. (0,5) |
|---|---|---|---|---|---|---|---|---|---|---|
| regras_v0.1 | 2026-12-04 | baseline simbolico | {"n_regras": 12} | PT-BR v1 (464 ex. treino, sha 7ec5a8ef) | 0.02 / 0.02 | 1.000 | 0.646 | 0.785 | 0.823 | 0.000 |
| tfidf_logreg_v0.2 | 2026-12-04 | baseline estatistico | {"C": 4.0, "class_weight": "balanced", "max_iter": 2000} | PT-BR v1 (464 ex. treino, sha 7ec5a8ef) | 0.73 / 0.77 | 0.752 | 0.948 | 0.839 | 0.948 | 0.486 |
| hibrido_v0.3 | 2026-12-04 | hibrido (em producao na API) | {"C": 4.0, "combinacao": "media simples"} | PT-BR v1 (464 ex. treino, sha 7ec5a8ef) | 0.36 / 0.39 | 1.000 | 0.646 | 0.785 | 0.992 | 0.000 |
| mdeberta_lora_v1 | 2026-12-04 | modelo profundo (LoRA) | {"model": "microsoft/mdeberta-v3-base", "lora_r": 8, "lora_alpha": 16, "lora_dropout": 0.1, "target_modules": ["query_proj", "value_proj"], "lr": 0.0002, "epochs": 4, "batch_size": 16, "max_len": 256, "seed": 42} | PT-BR v1 (464 ex. treino, sha 7ec5a8ef) | 0.90 / 0.90 | 0.768 | 1.000 | 0.869 | 0.955 | 0.347 |

Métricas no conjunto de teste com limite 0,5. Para métricas nos limites escolhidos veja `reports/comparacao_modelos.md`.
Versão em produção na API: **hibrido_v0.3**. O `mdeberta_lora_v1` foi treinado no Colab (T4) e avaliado, mas a API ainda não o carrega (muitos falsos positivos em hard negatives, ver `governance/RISCOS.md`).
