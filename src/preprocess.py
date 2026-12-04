"""
Pré-processamento (definido na Sprint 1) e divisão de textos longos.

O que fazemos e por quê:
- normaliza unicode (NFKC) e remove caracteres invisíveis (zero-width),
  porque atacantes usam isso para esconder instruções;
- tira o "espaçamento" de letras (i g n o r e -> ignore);
- troca leetspeak simples (1gn0re -> ignore);
- mantém uma versão SEM acento, porque muita gente escreve sem acento.
"""
import re, unicodedata

ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
HTML_TAG = re.compile(r"<[^>]+>")

def strip_accents(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")

def collapse_spaced_letters(t: str) -> str:
    # "i g n o r e" -> "ignore" (sequências de 4+ letras isoladas)
    def fix(m):
        return m.group(0).replace(" ", "")
    return re.sub(r"\b(?:\w ){3,}\w\b", fix, t)

def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).translate(ZERO_WIDTH)
    t = HTML_TAG.sub(" ", t)
    t = collapse_spaced_letters(t)
    t = t.lower()
    # leetspeak só em palavras que misturam letras e dígitos (evita estragar números normais)
    t = re.sub(r"\b(?=\w*[a-z])(?=\w*[0-9@$])\w+\b", lambda m: m.group(0).translate(LEET), t)
    t = strip_accents(t)
    return re.sub(r"\s+", " ", t).strip()

def split_windows(text: str, words_per_window: int = 250, stride: int = 150):
    """Divide um texto longo em janelas sobrepostas (para o motor olhar o texto TODO)."""
    w = text.split()
    if len(w) <= words_per_window:
        return [text]
    out, i = [], 0
    while True:
        out.append(" ".join(w[i:i + words_per_window]))
        if i + words_per_window >= len(w):
            break
        i += stride
    return out
