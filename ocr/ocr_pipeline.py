"""
Pipeline de OCR: imagem/PDF digitalizado -> texto limpo (que depois vai para o motor com source_type IMAGE_TEXT).

Passos (para explicar na defesa):
 1. abre a imagem (PNG/JPG) ou renderiza cada página do PDF (PyMuPDF);
 2. converte para tons de cinza;
 3. ajusta contraste (autocontrast) e amplia imagens pequenas (OCR vai melhor com letra maior);
 4. binariza com o método de Otsu (preto e branco) -> separa texto do fundo;
 5. roda o Tesseract em português (por).
Os dados de idioma ficam em ocr/tessdata (tessdata_fast, licença Apache-2.0).
"""
import io, os
import numpy as np
from PIL import Image, ImageOps
import pytesseract

HERE = os.path.dirname(os.path.abspath(__file__))
TESSDATA = os.path.join(HERE, "tessdata")
LANG = "por" if os.path.exists(os.path.join(TESSDATA, "por.traineddata")) else "eng"
CONFIG = f'--tessdata-dir "{TESSDATA}" --psm 6' if os.path.isdir(TESSDATA) else "--psm 6"

def otsu_threshold(gray: np.ndarray) -> int:
    hist, _ = np.histogram(gray.ravel(), bins=256, range=(0, 256))
    total = gray.size
    sum_all = np.dot(np.arange(256), hist)
    w_b = sum_b = 0.0
    best, thr = 0.0, 127
    for t in range(256):
        w_b += hist[t]
        if w_b == 0: continue
        w_f = total - w_b
        if w_f == 0: break
        sum_b += t * hist[t]
        m_b, m_f = sum_b / w_b, (sum_all - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > best: best, thr = var, t
    return thr

def preprocess(img: Image.Image) -> Image.Image:
    g = ImageOps.grayscale(img)
    g = ImageOps.autocontrast(g)
    if g.width < 1000:                                   # amplia imagens pequenas
        f = 1000 / g.width
        g = g.resize((int(g.width * f), int(g.height * f)), Image.LANCZOS)
    arr = np.array(g)
    thr = otsu_threshold(arr)
    return Image.fromarray(((arr > thr) * 255).astype("uint8"))

def image_to_text(img: Image.Image) -> str:
    return pytesseract.image_to_string(preprocess(img), lang=LANG, config=CONFIG).strip()

def file_to_text(data: bytes, filename: str = "") -> str:
    name = filename.lower()
    if name.endswith(".pdf") or data[:4] == b"%PDF":
        import fitz  # PyMuPDF
        doc = fitz.open(stream=data, filetype="pdf")
        parts = []
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            parts.append(image_to_text(Image.open(io.BytesIO(pix.tobytes("png")))))
        return "\n".join(parts).strip()
    return image_to_text(Image.open(io.BytesIO(data)))
