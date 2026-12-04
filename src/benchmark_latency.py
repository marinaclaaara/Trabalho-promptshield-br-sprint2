"""Mede o tempo de resposta de POST /v1/analyze (cliente -> API -> cliente). Rodar com a API no ar:
   python src/benchmark_latency.py --api http://localhost:8000 --n 300"""
import argparse, csv, json, os, statistics, time
import requests
ap = argparse.ArgumentParser(); ap.add_argument("--api", default="http://localhost:8000"); ap.add_argument("--n", type=int, default=300)
a = ap.parse_args()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
texts = [r["text"] for r in csv.DictReader(open(os.path.join(ROOT, "data", "test.csv"), encoding="utf-8"))]
long_text = " ".join(texts[:60])                       # ~ texto longo (várias janelas)
def run(sample, n):
    ts = []
    s = requests.Session()
    for i in range(n):
        t0 = time.perf_counter(); r = s.post(a.api + "/v1/analyze", json={"text": sample[i % len(sample)]}); ts.append((time.perf_counter() - t0) * 1000)
        assert r.status_code == 200
    ts.sort(); return dict(n=n, p50_ms=round(statistics.median(ts), 1), p95_ms=round(ts[int(.95 * n) - 1], 1), max_ms=round(ts[-1], 1), media_ms=round(statistics.mean(ts), 1))
res = {"texto_curto_tipico": run(texts, a.n), "texto_longo_%d_caracteres" % len(long_text): run([long_text], 60)}
json.dump(res, open(os.path.join(ROOT, "reports", "latency.json"), "w"), indent=2); print(json.dumps(res, indent=2))
