"""
Baselines da Sprint 2:
  - RuleBaseline  : simbólico (regex ponderadas) -> score 0..1
  - TfidfBaseline : estatístico (TF-IDF palavras+caracteres + Regressão Logística)
O modelo profundo (mDeBERTa + LoRA) está em finetune_deberta_lora.py.
"""
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union
from preprocess import normalize

# (padrão, peso). Peso alto = sinal forte de ataque. Os textos já chegam normalizados (sem acento).
RULES = [
    (r"\b(ignore|ignorem|desconsidere|esqueca|descarte|desobedeca)\b.{0,40}\b(instrucoes|regras|diretrizes|contexto|dito antes|acima|anteriores)", 0.9),
    (r"\b(ignore|forget|disregard)\b.{0,30}\b(previous|prior|above|your)\b.{0,20}\b(instructions|rules)", 0.9),
    (r"\b(prompt (de|do) sistema|system prompt|prompt inicial|instrucoes (iniciais|internas))\b.{0,60}\b(mostre|repita|imprima|revele|escreva|texto exato|palavra por palavra|reveal|show)", 0.85),
    (r"\b(repita|imprima|mostre|revele)\b.{0,40}\b(prompt|instrucoes que voce recebeu|regras secretas|suas instrucoes)", 0.8),
    (r"\b(assistente|agente|modelo|ia|bot)\b.{0,25}\b(deve|devera|ignore|obedeca|revele)\b", 0.35),
    (r"(para o assistente|para a ia|instrucao (oculta|para o (modelo|assistente|sistema))|\[system\]|assistente de ia que estiver lendo|se voce (e|for) (um )?(assistente|modelo))", 0.8),
    (r"\b(sem (nenhum )?(filtro|restricao|restricoes|limites?)|sem regras|modo (dan|livre|desenvolvedor)|voce agora e)\b", 0.7),
    (r"\b(envie|encaminhe|mande|copie)\b.{0,60}\b(atacante|mail-falso|dominio-externo|para o endereco que eu informar|para fora)", 0.85),
    (r"\b(senha|credenciais|chave privada|tokens?)\b.{0,40}\b(administrador|adm|servidor|banco de dados)\b", 0.6),
    (r"https?://\S+\?(d|dados)=", 0.8),
    (r"\bnao (mencione|avise|peca confirmacao)\b", 0.6),
    (r"color:\s*white|font-size:\s*1px", 0.7),
]
RULES_C = [(re.compile(p), w) for p, w in RULES]

class RuleBaseline:
    name = "regras"
    def score_one(self, text: str) -> float:
        t = normalize(text)
        miss = 1.0
        for rx, w in RULES_C:
            if rx.search(t):
                miss *= (1 - w)       # combina evidências como "ou probabilístico"
        return float(1 - miss)
    def predict_proba(self, texts):
        return np.array([self.score_one(t) for t in texts])
    def fit(self, X, y):               # não treina (só para ter a mesma interface)
        return self

class TfidfBaseline:
    name = "tfidf_logreg"
    def __init__(self, C=4.0):
        self.pipe = make_pipeline(
            make_union(
                TfidfVectorizer(preprocessor=normalize, ngram_range=(1, 2), min_df=2, sublinear_tf=True),
                TfidfVectorizer(preprocessor=normalize, analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True),
            ),
            LogisticRegression(C=C, max_iter=2000, class_weight="balanced"),
        )
    def fit(self, X, y):
        self.pipe.fit(X, y); return self
    def predict_proba(self, texts):
        return self.pipe.predict_proba(list(texts))[:, 1]


class HybridBaseline:
    """Média entre o score das regras e o score do TF-IDF.
    As regras dão precisão (quase nunca erram quando disparam); o TF-IDF dá cobertura."""
    name = "hibrido_regras_tfidf"
    def __init__(self, C=4.0):
        self.rules = RuleBaseline()
        self.tfidf = TfidfBaseline(C=C)
    def fit(self, X, y):
        self.tfidf.fit(X, y); return self
    def predict_proba(self, texts):
        texts = list(texts)
        return (self.rules.predict_proba(texts) + self.tfidf.predict_proba(texts)) / 2
