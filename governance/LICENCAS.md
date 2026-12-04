# Licenças e origem dos dados e modelos

## Dados
| Item | Origem | Licença |
|---|---|---|
| dataset_ptbr_v1.csv (848 exemplos) | templates escritos com IA generativa (Claude) + expansão por script | autoral do grupo, uso acadêmico |
| robustness_eval.csv | escrito à mão | autoral do grupo |
| ocr/test_images, robot/simulated_env | criados pelo grupo (fictícios) | autoral do grupo |
| deepset/prompt-injections (Hugging Face) | **ainda não usado** (planejado: traduzir para PT-BR) | conferir na página do dataset antes de usar |

## Modelos e bibliotecas
| Item | Uso | Licença |
|---|---|---|
| scikit-learn (TF-IDF, LogisticRegression) | baseline estatístico e híbrido | BSD-3 |
| microsoft/mdeberta-v3-base | modelo profundo (fine-tuning pendente de execução) | MIT |
| peft / transformers | LoRA | Apache-2.0 |
| Tesseract OCR + tessdata_fast `por` | OCR (arquivo em `ocr/tessdata/por.traineddata`) | Apache-2.0 |
| FastAPI / Uvicorn / Pydantic | API | MIT / BSD / MIT |
| python-docx, Pillow, pytesseract | leitura de .docx, imagens, ponte para o Tesseract | MIT / HPND / Apache-2.0 |
| **PyMuPDF** | ler/renderizar PDF | **AGPL-3.0** (ou comercial). Ok para trabalho acadêmico. Se a Intelliway quiser incorporar o código, trocar por pypdf/pdfplumber ou obter licença comercial. |
