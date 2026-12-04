"""
Fine-tuning do modelo profundo para PT-BR: mDeBERTa-v3 (multilíngue) + LoRA.

ATENÇÃO: este script precisa de GPU/internet (baixa o modelo do Hugging Face) e NÃO foi executado no
ambiente em que o repositório foi montado (sem acesso ao Hugging Face). Rode no Google Colab (GPU T4) ou
na máquina do grupo:
    pip install torch transformers peft accelerate
    python src/finetune_deberta_lora.py            # treina o LoRA e gera reports/deep_scores_mdeberta_lora.json
    python src/finetune_deberta_lora.py --original # gera o score do modelo ORIGINAL (sem fine-tuning) para comparação
    python src/train_and_evaluate.py               # reavalia tudo, inclusive o modelo profundo, e atualiza limites e registro

Por que LoRA? Em vez de ajustar os ~280M parâmetros do modelo, treinamos só pequenas matrizes (rank 8) nas
camadas de atenção (query/value). Fica barato, rápido e gera um adaptador pequeno (alguns MB) fácil de versionar.
"""
import argparse, csv, json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = "microsoft/mdeberta-v3-base"
OUT = os.path.join(ROOT, "models", "mdeberta_lora_v1")
MAX_LEN = 256          # janelas de ~190 palavras; textos maiores são divididos em janelas na hora da inferência
PARAMS = dict(model=MODEL, lora_r=8, lora_alpha=16, lora_dropout=0.1, target_modules=["query_proj", "value_proj"],
              lr=2e-4, epochs=4, batch_size=16, max_len=MAX_LEN, seed=42)

def load(name):
    rows = list(csv.DictReader(open(os.path.join(ROOT, "data", name), encoding="utf-8")))
    return [r["text"] for r in rows], [int(r["label"]) for r in rows]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--original", action="store_true"); args = ap.parse_args()
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    from peft import LoraConfig, get_peft_model, PeftModel
    torch.manual_seed(PARAMS["seed"]); np.random.seed(PARAMS["seed"])
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(MODEL, use_fast=False)  # tokenizer lento: o rápido falha com o mDeBERTa em versões novas do transformers
    model = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=2)
    name = "mdeberta_original" if args.original else "mdeberta_lora"

    if not args.original:
        model = get_peft_model(model, LoraConfig(task_type="SEQ_CLS", r=PARAMS["lora_r"], lora_alpha=PARAMS["lora_alpha"],
                                                 lora_dropout=PARAMS["lora_dropout"], target_modules=PARAMS["target_modules"]))
        model.print_trainable_parameters()
        Xtr, ytr = load("train.csv")
        enc = tok(Xtr, truncation=True, max_length=MAX_LEN, padding=True, return_tensors="pt")
        ds = list(zip(enc["input_ids"], enc["attention_mask"], torch.tensor(ytr)))
        dl = DataLoader(ds, batch_size=PARAMS["batch_size"], shuffle=True)
        opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=PARAMS["lr"])
        model.to(dev).train()
        for ep in range(PARAMS["epochs"]):
            tot = 0
            for ids, att, y in dl:
                out = model(input_ids=ids.to(dev), attention_mask=att.to(dev), labels=y.to(dev))
                out.loss.backward(); opt.step(); opt.zero_grad(); tot += out.loss.item()
            print(f"época {ep + 1}/{PARAMS['epochs']}  loss médio {tot / len(dl):.4f}")
        model.save_pretrained(OUT); tok.save_pretrained(OUT)
        json.dump(PARAMS, open(os.path.join(OUT, "params.json"), "w"), indent=2)

    model.to(dev).eval()
    def score(texts):
        out = []
        for i in range(0, len(texts), 32):
            e = tok(texts[i:i + 32], truncation=True, max_length=MAX_LEN, padding=True, return_tensors="pt").to(dev)
            with torch.no_grad():
                out += torch.softmax(model(**e).logits, -1)[:, 1].cpu().tolist()
        return out
    scores = {sp: score(load(f)[0]) for sp, f in [("val", "val.csv"), ("test", "test.csv"), ("hn_eval", "hn_eval.csv"), ("robustness", "robustness_eval.csv")]}
    json.dump(scores, open(os.path.join(ROOT, "reports", f"deep_scores_{name}.json"), "w"))
    print("scores salvos em reports/ - agora rode: python src/train_and_evaluate.py")

if __name__ == "__main__":
    main()
