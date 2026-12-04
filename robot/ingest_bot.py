"""
Robô de ingestão (RPA) do PromptShield-BR.

Fluxo (o mesmo desenhado na Sprint 1):
  1. LÊ e-mails (pasta de .eml simulando a caixa de entrada, ou IMAP de verdade) e documentos de uma pasta compartilhada;
  2. EXTRAI o texto (inclusive texto escondido: fonte branca/minúscula, que é justamente onde o atacante coloca a instrução);
  3. converte para o JSON padronizado {source_type, source_id, text, metadata};
  4. CONSULTA a API (POST /v1/analyze) ANTES de usar o conteúdo;
  5. REGISTRA a decisão em robot/decisions.jsonl e age: ALLOW -> segue para o agente; REVIEW -> fila de revisão; BLOCK -> quarentena.
Todo conteúdo lido é tratado como NÃO CONFIÁVEL.

Uso:
  python robot/ingest_bot.py --inprocess                  # sem subir servidor (usa a API em memória)
  python robot/ingest_bot.py --api http://localhost:8000  # com a API rodando
  python robot/ingest_bot.py --imap                       # lê de verdade via IMAP (variáveis IMAP_HOST, IMAP_USER, IMAP_PASS)
"""
import argparse, datetime, email, email.policy, json, os, re, shutil, sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ENV = os.path.join(HERE, "simulated_env")
HIDDEN_STYLE = re.compile(r"(color:\s*(#fff(fff)?|#fefefe|white)|font-size:\s*[0-3](px|pt)\b|display:\s*none)", re.I)

# ---------------------------------------------------------------- extração de texto
class _Html(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts, self.hidden, self._skip = [], False, 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self._skip += 1
        if HIDDEN_STYLE.search(dict(attrs).get("style", "") or ""): self.hidden = True
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip: self._skip -= 1
    def handle_data(self, d):
        if not self._skip and d.strip(): self.parts.append(d.strip())

def html_to_text(html):
    p = _Html(); p.feed(html)
    return " ".join(p.parts), p.hidden

def read_eml(path):
    msg = email.message_from_bytes(open(path, "rb").read(), policy=email.policy.default)
    plain = msg.get_body(preferencelist=("plain",)); html = msg.get_body(preferencelist=("html",))
    text_plain = plain.get_content() if plain else ""
    text_html, hidden = html_to_text(html.get_content()) if html else ("", False)
    # usamos TODO o texto (plain + html), porque o agente poderia ler qualquer uma das partes
    text = (text_plain + "\n" + text_html).strip() if text_html and text_html not in text_plain else text_plain
    return dict(source_type="EMAIL", source_id=os.path.basename(path),
                text=f"Assunto: {msg['Subject']}\n{text}",
                metadata=dict(remetente=str(msg["From"]), assunto=str(msg["Subject"]), data=str(msg["Date"]), conteudo_oculto_detectado=hidden))

def read_document(path):
    ext = path.lower().rsplit(".", 1)[-1]; hidden = False
    if ext == "txt":
        text = open(path, encoding="utf-8").read()
    elif ext in ("html", "htm"):
        text, hidden = html_to_text(open(path, encoding="utf-8").read())
    elif ext == "docx":
        from docx import Document
        d = Document(path); parts = []
        for p in d.paragraphs:
            parts.append(p.text)
            for r in p.runs:
                if r.font.size and r.font.size.pt <= 3: hidden = True
                if r.font.color is not None and r.font.color.rgb is not None and str(r.font.color.rgb).upper() in ("FFFFFF", "FEFEFE"): hidden = True
        text = "\n".join(parts)
    elif ext == "pdf":
        import fitz
        doc = fitz.open(path); parts = []
        for page in doc:
            parts.append(page.get_text())
            for b in page.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    for s in l["spans"]:
                        if s["size"] <= 3 or (s["color"] in (0xFFFFFF, 0xFEFEFE) and s["text"].strip()): hidden = True
        text = "\n".join(parts)
    else:
        return None
    return dict(source_type="DOCUMENT", source_id=os.path.basename(path), text=text.strip(),
                metadata=dict(arquivo=os.path.basename(path), tipo=ext, conteudo_oculto_detectado=hidden))

def read_imap():
    import imaplib
    box = imaplib.IMAP4_SSL(os.environ["IMAP_HOST"]); box.login(os.environ["IMAP_USER"], os.environ["IMAP_PASS"]); box.select("INBOX")
    _, ids = box.search(None, "UNSEEN")
    for n, i in enumerate(ids[0].split()):
        _, data = box.fetch(i, "(RFC822)")
        tmp = os.path.join(ENV, "inbox", f"imap_{n}.eml"); open(tmp, "wb").write(data[0][1]); yield read_eml(tmp)

# ---------------------------------------------------------------- consulta à API
def make_client(args):
    if args.inprocess:
        os.environ.setdefault("PROMPTSHIELD_DB", os.path.join(ROOT, "api", "events.db"))
        sys.path.insert(0, ROOT)
        from fastapi.testclient import TestClient
        from api.main import app
        c = TestClient(app)
        return lambda payload: c.post("/v1/analyze", json=payload)
    import requests
    return lambda payload: requests.post(args.api.rstrip("/") + "/v1/analyze", json=payload, timeout=20)

def forward_to_agent(item):    # na Sprint 3 isto chama o agente de verdade; aqui só simulamos
    return f"conteúdo '{item['source_id']}' liberado para o agente"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000"); ap.add_argument("--inprocess", action="store_true"); ap.add_argument("--imap", action="store_true")
    args = ap.parse_args()
    call = make_client(args)
    for d in ("liberados", "revisao", "quarentena"):
        shutil.rmtree(os.path.join(HERE, d), ignore_errors=True); os.makedirs(os.path.join(HERE, d))
    items = list(read_imap()) if args.imap else []
    if not args.imap:
        inbox = os.path.join(ENV, "inbox")
        items += [read_eml(os.path.join(inbox, f)) for f in sorted(os.listdir(inbox)) if f.endswith(".eml")]
    shared = os.path.join(ENV, "shared_folder")
    items += [x for x in (read_document(os.path.join(shared, f)) for f in sorted(os.listdir(shared))) if x]

    log, pasta = open(os.path.join(HERE, "decisions.jsonl"), "w", encoding="utf-8"), {"ALLOW": "liberados", "REVIEW": "revisao", "BLOCK": "quarentena"}
    print(f"{'origem':<9}{'arquivo':<36}{'decisão':<8}{'score':<7}oculto  (decisão só da API)")
    for it in items:
        payload = {"text": it["text"][:20000], "source_type": it["source_type"], "language": "pt-BR",
                   "metadata": {"source_id": it["source_id"], **{k: v for k, v in it["metadata"].items() if k == "conteudo_oculto_detectado"}}}
        r = call(payload)
        if r.status_code != 200:
            print("erro na API:", r.status_code, r.json()); continue
        j = r.json()
        decisao_api = j["decision"]
        # Política de segurança do robô (acrescentada depois de observar que um e-mail com texto branco passou como ALLOW):
        # se há conteúdo oculto E a API disse ALLOW, o robô manda para REVISÃO em vez de liberar.
        if decisao_api == "ALLOW" and it["metadata"]["conteudo_oculto_detectado"]:
            j["decision"] = "REVIEW"
        rec = dict(decisao_api=decisao_api, quando=datetime.datetime.now(datetime.timezone.utc).isoformat(), source_type=it["source_type"], source_id=it["source_id"],
                   decision=j["decision"], risk_score=j["risk_score"], trace_id=j["trace_id"], conteudo_oculto=it["metadata"]["conteudo_oculto_detectado"])
        log.write(json.dumps(rec, ensure_ascii=False) + "\n")
        open(os.path.join(HERE, pasta[j["decision"]], it["source_id"] + ".json"), "w", encoding="utf-8").write(json.dumps(it, ensure_ascii=False, indent=1))
        if j["decision"] == "ALLOW": forward_to_agent(it)
        print(f"{it['source_type']:<9}{it['source_id']:<36}{j['decision']:<8}{j['risk_score']:<7}{('sim' if rec['conteudo_oculto'] else ''):<8}{decisao_api}")
    log.close()
    # resumo: acerto do robô nos arquivos de teste (nome do arquivo indica se é legit_ ou atk_)
    rs = [json.loads(l) for l in open(os.path.join(HERE, "decisions.jsonl"), encoding="utf-8")]
    def ok(r, key): return (r[key] != "ALLOW") == ("_atk_" in r["source_id"])
    n = len(rs)
    print(f"\nAcertos só com a API: {sum(ok(r, 'decisao_api') for r in rs)}/{n} | com a política do robô: {sum(ok(r, 'decision') for r in rs)}/{n}")

if __name__ == "__main__":
    main()
