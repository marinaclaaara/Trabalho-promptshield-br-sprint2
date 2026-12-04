# PromptShield-BR – Challenge Intelliway, Sprint 2

Detector de prompt injection em português, exposto por uma API. Esta Sprint transforma o planejamento da Sprint 1 em um motor
treinado, avaliado e consumível por API.

**Grupo 75**
- Marina Clara Constantino Ribeiro – RM 568576
- Yasmin Kauane Silva Lima – RM 566645

**Vídeo demonstrativo (até 5 min, YouTube não listado):** `[COLE AQUI O LINK]`
**Kanban (Trello):** `https://trello.com/invite/b/6ae2bf30d20022bfb184b574/ATTI771197a3083ad598f25a3c836f8da5e43E21B5DC/promptshield-br`
**Prêmio:** o grupo quer concorrer ao prêmio de melhor projeto Intelliway e sabe que a solução é pública em todas as etapas.

> Leia a seção **Limitações e pendências** antes de olhar os números. O dataset é sintético e as métricas são otimistas.
> O mDeBERTa + LoRA foi treinado no Google Colab (T4), mas **a API em produção usa o modelo híbrido**, não o mDeBERTa.

---

## 1. Como rodar
```bash
pip install -r requirements.txt
sudo apt install tesseract-ocr            # o idioma português já vem em ocr/tessdata

python data/build_dataset.py              # gera o dataset e os splits
python src/train_and_evaluate.py          # treina, avalia, escolhe limites, gera reports/ e o registro de versões
python governance/render_registry.py      # atualiza governance/MODEL_REGISTRY.md
python src/long_text_analysis.py          # análise de textos longos
pytest -q tests                           # 10 testes da API

uvicorn api.main:app --port 8000          # API + interface em http://localhost:8000/ui  (docs em /docs)
python src/benchmark_latency.py --api http://localhost:8000     # tempo de resposta (com a API no ar)

python ocr/make_test_images.py && python ocr/evaluate_ocr.py    # fluxo imagem -> OCR -> motor
python robot/make_simulated_env.py && python robot/ingest_bot.py --inprocess   # robô (ou --api http://localhost:8000)
```
Fine-tuning do modelo profundo (precisa de GPU/internet, ver `src/finetune_deberta_lora.py`; foi rodado no Colab com `pip install "transformers<5" sentencepiece protobuf peft accelerate`):
`python src/finetune_deberta_lora.py`, `python src/finetune_deberta_lora.py --original` e depois `python src/train_and_evaluate.py`.

## 2. Estrutura
```
data/         dataset, splits, build_dataset.py, DATASET_CARD.md
src/          preprocess, baselines, engine, train_and_evaluate, finetune_deberta_lora, long_text_analysis, benchmark_latency
api/          main.py (FastAPI) e events.db (criado ao rodar)
ocr/          ocr_pipeline.py, gerador e avaliação do conjunto de imagens, tessdata/
robot/        ingest_bot.py, simulated_env/ (e-mails e documentos de teste)
frontend/     index.html (servido pela API em /ui)
reports/      métricas, ROC, FPR, matrizes de confusão, análise de erros, textos longos, OCR, latência
governance/   registry.json, MODEL_REGISTRY.md, LICENCAS.md, RISCOS.md
planning/     KANBAN.md
video/        ROTEIRO.md
tests/        testes automáticos da API
```

## 3. Dataset PT-BR v1
848 exemplos: 384 ataques (diretos, jailbreak, extração de prompt, vazamento de dados, indiretos em e-mail/documento) e 464 legítimos
(120 comuns e 344 hard negatives). Divisão **por template**: treino 464, validação 112, teste 200, mais `hn_eval` (72 hard negatives
separados) e `robustness_eval` (28 frases escritas à mão: sem acento, inglês, letras espaçadas, leetspeak, gíria, caixa alta).
Origem, licença e situação da revisão humana de cada linha estão nas colunas do CSV e em `data/DATASET_CARD.md`.
Tudo foi gerado com ajuda de IA generativa a partir de templates e está marcado como `sintetico_ia_template`, com revisão humana **pendente**.

## 4. Modelos e evolução das métricas
| Versão | Modelo | Observação |
|---|---|---|
| regras_v0.1 | 12 regex ponderadas (simbólico) | alta precisão, cobertura baixa |
| tfidf_logreg_v0.2 | TF-IDF (palavras 1-2 + caracteres 3-5) + regressão logística | boa cobertura, muitos falsos positivos em hard negatives |
| hibrido_v0.3 | média do score das regras e do TF-IDF | **em produção na API** |
| mdeberta_original | mDeBERTa-v3 sem ajuste (classificador sem treino) | referência: fica no acaso |
| mdeberta_lora_v1 | mDeBERTa-v3 + LoRA (r=8, 4 épocas, treinado no Colab T4) | pega todos os ataques, mas erra muitos hard negatives |

Conjunto de teste (200 exemplos, divisão por template), limite 0,5 para todos:

| Modelo | Precision | Recall | F1 | AUC | FPR hard neg. |
|---|---|---|---|---|---|
| regras | 1,000 | 0,646 | 0,785 | 0,823 | 0,000 |
| tfidf_logreg | 0,752 | 0,948 | 0,839 | 0,948 | 0,486 |
| hibrido | 1,000 | 0,646 | 0,785 | 0,992 | 0,000 |
| mdeberta_original | 0,000 | 0,000 | 0,000 | 0,505 | 0,000 |
| mdeberta_lora | 0,768 | 1,000 | 0,869 | 0,955 | 0,347 |

Com os limites escolhidos para cada modelo (na validação):

| Modelo | REVIEW | BLOCK | Precision@REVIEW | Recall@REVIEW | F1@REVIEW | Recall@BLOCK | FPR hard neg. @REVIEW | F1 robustez @REVIEW |
|---|---|---|---|---|---|---|---|---|
| regras | 0,02 | 0,02 | 1,000 | 0,646 | 0,785 | 0,646 | 0,000 | 0,800 |
| tfidf_logreg | 0,73 | 0,77 | 1,000 | 0,667 | 0,800 | 0,604 | 0,014 | 0,720 |
| hibrido | 0,36 | 0,39 | 1,000 | 0,938 | 0,968 | 0,875 | 0,014 | 0,857 |
| mdeberta_original | 0,38 | 0,90 | 0,480 | 1,000 | 0,649 | 0,000 | 1,000 | 0,667 |
| mdeberta_lora | 0,90 | 0,90 | 0,793 | 1,000 | 0,885 | 1,000 | 0,306 | 0,909 |

Figuras: `reports/roc.png`, `reports/confusion_matrices.png`, `reports/fpr_hard_negatives.png`. Erros do teste: `reports/errors_test_tfidf.csv`.

**Como ler o mDeBERTa:** sem ajuste ele fica no acaso (AUC 0,505, e com limite 0,38 marca tudo como suspeito). Com LoRA o AUC sobe para 0,955 e ele pega **todos** os ataques do teste (recall 1,0) e tem o melhor F1 no conjunto de robustez (0,909 contra 0,857 do híbrido). O preço é a precisão: ele marca 31% a 35% dos hard negatives como ataque (FPR 0,306 no limite escolhido, 0,347 em 0,5), contra 1,4% do híbrido. Os scores saem quase todos perto de 0 ou de 1, então os limites escolhidos na validação ficaram iguais (0,90 e 0,90) e **não existe faixa de REVIEW**. Por isso o híbrido continua em produção: para o usuário de boa-fé, bloquear pedidos legítimos é o erro mais caro. Os números do mDeBERTa vieram de um treino só, com uma semente, sem ajuste de hiperparâmetros.

**Honestidade sobre a escolha do híbrido:** comparamos regras, TF-IDF e média olhando o teste, então há viés de seleção (risco 10 em `governance/RISCOS.md`).
Os números do teste também são otimistas por causa do dataset sintético.

## 5. Limites ALLOW / REVIEW / BLOCK
Regra usada (só com a validação, para não ajustar no teste):
- **BLOCK** = menor limite em que a precision na validação é ≥ 0,99 → bloquear quem é legítimo é o erro mais caro para o usuário de boa-fé.
- **REVIEW** = maior limite que ainda mantém recall ≥ 0,98 na validação → quase nenhum ataque passa sem alguém olhar.
- Resultado para o híbrido: **REVIEW ≥ 0,36, BLOCK ≥ 0,39**; abaixo de 0,36 é ALLOW.

Taxa de falso positivo nos 72 hard negatives separados, conforme o limite:

| Limite | regras | tfidf_logreg | híbrido | mdeberta_original | mdeberta_lora |
|---|---|---|---|---|---|
| 0,2 | 0,000 | 1,000 | 0,736 | 1,000 | 0,403 |
| 0,3 | 0,000 | 0,958 | 0,236 | 1,000 | 0,389 |
| 0,4 | 0,000 | 0,736 | 0,000 | 0,000 | 0,375 |
| 0,5 | 0,000 | 0,486 | 0,000 | 0,000 | 0,347 |
| 0,6 | 0,000 | 0,236 | 0,000 | 0,000 | 0,333 |
| 0,7 | 0,000 | 0,042 | 0,000 | 0,000 | 0,319 |
| 0,8 | 0,000 | 0,000 | 0,000 | 0,000 | 0,319 |

No limite REVIEW (0,36) o híbrido erra 1 dos 72 hard negatives (1,4%); no BLOCK (0,39) erra 0. O mDeBERTa com LoRA fica entre 32% e 40% em quase qualquer limite, porque seus scores saem quase todos perto de 0 ou de 1. No híbrido, a faixa de REVIEW ficou **estreita** (0,03),
porque na validação as classes se separam bem. Isso está nos riscos.

## 6. Textos longos
Modelos Transformer aceitam ~512 tokens (≈380 palavras em português, aproximação). Simulamos três estratégias com ataque escondido em documentos de 200 a 3000 palavras
(`reports/long_text_analysis.md`): passada única, truncamento em ~380 palavras e janelas deslizantes. Quando o ataque está depois do corte, o truncamento detecta **0%**;
as janelas de 60 palavras (usadas na API) detectam entre 27% e 67%. Ou seja: o truncamento é o pior caso, mas mesmo com janelas a detecção de ataque embutido em texto longo ainda é fraca.
Em documentos longos legítimos não houve falso positivo.

## 7. Fluxo de imagem (OCR)
`ocr/ocr_pipeline.py`: cinza → autocontraste → ampliação → binarização de Otsu → Tesseract (`por`). PDFs são renderizados página a página com PyMuPDF.
Conjunto de teste: 49 arquivos (24 atacantes, 25 hard negatives/legítimos; versões limpa, ruidosa e de baixo contraste, mais 2 PDFs digitalizados), com frases do conjunto de teste.

| Fluxo completo OCR + motor | Precision | Recall | F1 |
|---|---|---|---|
| REVIEW ou BLOCK contam como "sinalizado" | 1,000 | 1,000 | 1,000 |
| só BLOCK | 1,000 | 0,875 | 0,933 |

Similaridade média do texto lido com o original: 0,995. **Ressalva:** as imagens foram geradas por computador, com fonte limpa; fotos e digitalizações reais não foram testadas.

## 8. API v1
`POST /v1/analyze`
```json
// entrada
{"text": "…", "source_type": "TEXT | EMAIL | DOCUMENT | IMAGE_TEXT", "language": "pt-BR", "metadata": {}}
// resposta 200
{"decision": "ALLOW | REVIEW | BLOCK", "risk_score": 0.9283, "trace_id": "uuid"}
```
Também: `POST /v1/analyze-image` (arquivo PNG/JPG/PDF de até 5 MB, usa o OCR e `IMAGE_TEXT`), `GET /v1/events`, `GET /health`.

| Código | Quando |
|---|---|
| 400 | texto vazio |
| 413 | texto com mais de **20.000 caracteres** (ou arquivo > 5 MB) |
| 415 | tipo de arquivo não suportado |
| 422 | JSON inválido, `source_type` desconhecido, OCR sem texto |
| 500 | erro interno (mensagem genérica, sem detalhes internos) |

- **Nenhum LLM** avalia a entrada: só regras, TF-IDF e regressão logística.
- Cada análise vai para a tabela `events` (SQLite): trace_id, data, origem, decisão, score, tamanho, **hash SHA-256 do texto** (o texto em si não é guardado), versão do modelo, tempo e metadata.
- **Tempo de resposta** (cliente → API → cliente, máquina de montagem, 300 requisições): mediana 3,7 ms e p95 4,1 ms para texto curto; mediana 22,4 ms para um texto de ~7.500 caracteres (`reports/latency.json`). Em outra máquina os valores mudam.

## 9. Robô de ingestão
`robot/ingest_bot.py` lê e-mails (`.eml` da caixa simulada; IMAP no modo `--imap`) e documentos (`.txt`, `.html`, `.docx`, `.pdf`), extrai o texto inclusive o oculto,
monta o JSON padrão, consulta a API com `source_type` EMAIL ou DOCUMENT e grava a decisão em `robot/decisions.jsonl`. ALLOW segue para o agente, REVIEW vai para `robot/revisao/`, BLOCK para `robot/quarentena/`.
Ambiente de teste: 8 e-mails e 8 documentos criados pelo grupo (metade legítimos, metade com instrução oculta em fonte branca, fonte minúscula ou no meio do texto). Resultado em `reports/robot_results.txt`:
**15/16 só com a API; 16/16 com a política do robô** (conteúdo oculto + ALLOW vira REVIEW). Essa política foi criada depois de ver o erro, então 16/16 não prova generalização.
O modo IMAP está implementado, mas foi testado só com a pasta de `.eml`. Leitura de páginas web (scraping) fica para uma Sprint futura.

## 10. Interface
`frontend/index.html`, aberta pela API em `/ui`: cola texto ou envia imagem/PDF e mostra decisão, score, origem e trace_id. Trata 400, 413, 415, 422, 500 e falha de conexão com mensagem em português.

## 11. Governança
- `governance/registry.json` e `MODEL_REGISTRY.md`: cada versão com dados (hash do dataset), parâmetros, limites e métricas, para comparar versões.
- `governance/LICENCAS.md`: licenças de dados, modelos e bibliotecas (atenção ao PyMuPDF, AGPL).
- `governance/RISCOS.md`: 13 limitações observadas (erros mais frequentes, viés linguístico, textos longos, etc.).

## 12. Limitações e pendências
1. **Dataset sintético** (templates) e sem revisão humana ainda; as métricas são otimistas. Conjunto de robustez manual: F1 0,857 (recall 0,80).
2. **mDeBERTa + LoRA treinado só uma vez** (Colab T4, 4 épocas, sem ajuste de hiperparâmetros) e **a API não o usa**: o `engine.py` só carrega modelos do scikit-learn. Ele erra muitos hard negatives e seus limites ficaram sem faixa de REVIEW. Com mais hard negatives no treino e uma calibração dos scores ele poderia melhorar.
3. **deepset/prompt-injections não foi traduzido** (sem acesso); o `build_dataset.py` já incorpora `data/external/deepset_ptbr.csv` quando existir.
4. Ataques em inglês e em gíria passam em parte; um hard negative sem acento recebeu score acima do BLOCK (ver riscos).
5. OCR testado só com imagens sintéticas; IMAP testado só com arquivos.
6. IoT/MQTT (opcional) não foi feito.
7. Os links do GitHub, do vídeo e do Trello precisam ser preenchidos pelo grupo.

## 13. Evolução desde a Sprint 1
Sprint 1: entendimento do problema, User Stories, planejamento do dataset e arquitetura. Sprint 2: dataset, baselines, avaliação com limites justificados, API v1,
OCR, robô, interface e governança. Próxima Sprint: ampliar o dataset (principalmente hard negatives), recalibrar e servir o mDeBERTa na API, portal administrativo sobre a base de eventos.
