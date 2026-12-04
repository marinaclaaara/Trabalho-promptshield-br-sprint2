# Kanban – Sprint 2 (espelhar no Trello do grupo)

## Feito nesta Sprint
- Dataset PT-BR v1 (848 exemplos, split por template, hard negatives, conjunto de robustez) + ficha do dataset
- Pré-processamento (normalização, letras espaçadas, leetspeak, sem acento)
- Baselines: regras (regex) e TF-IDF + Regressão Logística; modelo híbrido (média) em produção
- Avaliação: precision, recall, F1, AUC, matriz de confusão, curva ROC, FPR em hard negatives por limite
- Limites ALLOW / REVIEW / BLOCK escolhidos na validação e justificados
- Análise de textos longos (janelas x truncamento de 512 tokens)
- API v1: POST /v1/analyze (+ /v1/analyze-image), validação, erros 400/413/415/422/500, eventos em SQLite, 10 testes automáticos
- Tempo de resposta medido (p50 ≈ 4 ms para texto curto)
- Pipeline de OCR (cinza, contraste, Otsu, Tesseract `por`) + 49 imagens/PDFs de teste
- Robô de ingestão: 8 e-mails e 8 documentos (txt, html, docx, pdf) com instruções ocultas
- Interface web (texto e imagem, erros tratados)
- Governança: registro de versões, licenças, documento de riscos atualizado
- Fine-tuning do mDeBERTa + LoRA no Colab e comparação com o modelo original e os baselines

## Pendente (ficou para depois da entrega ou precisa dos alunos)
- Revisão humana dos exemplos sintéticos (coluna `revisao_humana`)
- Melhorar o mDeBERTa (mais hard negatives, calibração) e decidir se ele entra na API
- Traduzir o deepset/prompt-injections para PT-BR e incluir no dataset
- Testar OCR com fotos e digitalizações reais
- Testar o robô com IMAP real (código pronto, só testado com a pasta de .eml)
- Gravar o vídeo (roteiro em `video/ROTEIRO.md`), subir como "não listado" no YouTube e colocar o link no README e no .txt
- Criar o repositório privado, subir o projeto e convidar `fiap-tutoria` (o convite vale por 7 dias)
- (Opcional) IoT/MQTT ficou fora

## Sprint 3 – responsabilidades (sugestão, ajustem entre vocês)
| Frente | Responsável sugerido |
|---|---|
| Mais dados (inglês, gírias, textos longos), revisão humana, tradução do deepset | Marina |
| Fine-tuning mDeBERTa + LoRA e nova calibração dos limites | Yasmin |
| Portal administrativo lendo a base de eventos + autenticação | Marina |
| Robô: sinal de conteúdo oculto na API, teste com IMAP real | Yasmin |
| Vídeo, README, Trello e entrega | as duas |
