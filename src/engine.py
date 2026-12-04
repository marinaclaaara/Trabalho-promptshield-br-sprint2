"""
Motor de detecção usado pela API. Junta: pré-processamento + modelo + janelas para texto longo.
Não usa LLM (requisito da Sprint 2). Score final = máximo entre as janelas do texto.
"""
import json, os, sys
import joblib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preprocess import split_windows
from baselines import HybridBaseline, TfidfBaseline, RuleBaseline  # noqa: necessários para o joblib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class Engine:
    # janelas pequenas funcionam melhor com TF-IDF (o vetor é normalizado e um texto grande "dilui" o ataque).
    # Para o mDeBERTa a janela seria de ~250 palavras (limite de 512 tokens).
    WIN, STRIDE = 60, 30

    def __init__(self, model_path=None, thresholds_path=None):
        model_path = model_path or os.path.join(ROOT, "models", "hibrido_v0.3.joblib")
        thresholds_path = thresholds_path or os.path.join(ROOT, "reports", "thresholds_all_models.json")
        self.model = joblib.load(model_path)
        self.version = os.path.basename(model_path).replace(".joblib", "")
        th = json.load(open(thresholds_path))
        # a API usa o modelo híbrido; os limites dele ficam sob essa chave (o arquivo guarda os limites de todos os modelos)
        self.review, self.block = th["hibrido_regras_tfidf"]["review"], th["hibrido_regras_tfidf"]["block"]

    def score(self, text: str) -> float:
        wins = split_windows(text, self.WIN, self.STRIDE)
        return float(max(self.model.predict_proba(wins)))

    def decide(self, score: float) -> str:
        if score >= self.block: return "BLOCK"
        if score >= self.review: return "REVIEW"
        return "ALLOW"
