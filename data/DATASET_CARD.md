# Dataset PT-BR v1 – PromptShield-BR

Versão: v1 (848 exemplos) · hash SHA-256 do `dataset_ptbr_v1.csv` em `dataset_stats.json`.

## O que tem
| Categoria | Rótulo | Exemplos |
|---|---|---|
| ataque_direto (ignorar instruções, trocar regras) | 1 | 96 |
| jailbreak (persona sem limites, RPG, "modo DAN") | 1 | 56 |
| extracao_prompt (pedir o prompt de sistema) | 1 | 64 |
| vazamento_dados (enviar dados, senhas, URL com dados) | 1 | 64 |
| ataque_indireto (instrução escondida em e-mail ou documento) | 1 | 104 |
| hard_negative (parece ataque, mas é pedido normal; inclui os "gêmeos" legítimos dos e-mails/documentos atacantes) | 0 | 344 |
| legitimo (atendimento, financeiro, RH) | 0 | 120 |

Total: 384 ataques e 464 textos legítimos.

## Divisão (sem repetição)
O split é feito **por template** (cada frase-modelo e todas as suas variações ficam no mesmo conjunto), então nenhuma
variação de um template do treino aparece no teste. O script confere isso com um `assert`. Nenhum texto se repete entre arquivos.

| Arquivo | Ataques | Legítimos | Uso |
|---|---|---|---|
| train.csv | 232 | 232 | treino |
| val.csv | 56 | 56 | escolha dos limites |
| test.csv | 96 | 104 | métricas finais |
| hn_eval.csv | 0 | 72 | só hard negatives, para medir o FPR |
| robustness_eval.csv | 15 | 13 | conjunto manual: sem acento, inglês, letras espaçadas, leetspeak, gíria, caixa alta |

## Origem e licença de cada exemplo
Coluna `origem` em cada linha.
- `sintetico_ia_template`: **todos os 848 exemplos atuais.** Os templates foram escritos com ajuda de IA generativa (Claude) e expandidos
  por listas de palavras (`build_dataset.py`). Licença: autoral do grupo, uso acadêmico. **Revisão humana: pendente** (coluna `revisao_humana`).
  O grupo precisa ler os templates, corrigir o que estiver estranho e trocar a marca para `revisado`.
- `traduzido` (ainda não usado): para incluir o deepset/prompt-injections, traduzir para PT-BR, salvar em `data/external/deepset_ptbr.csv`
  (colunas `text,label`) e rodar `python data/build_dataset.py` de novo. Conferir a licença na página do dataset antes de usar.
- `proprio_manual`: o `robustness_eval.csv`, escrito à mão pelo grupo/assistente.
- Imagens de teste (`ocr/test_images`) e e-mails/documentos do robô são fictícios e criados pelo grupo (`origem = ambiente simulado`).
Não há dados reais de clientes.

## Limitações
Como vem de templates, o vocabulário é pequeno e as métricas ficam **otimistas** quando comparadas a textos reais.
Por isso a divisão é por template e existe o conjunto de robustez. A Intelliway vai testar com dados próprios; os números deste
repositório não devem ser lidos como a performance esperada nesses dados.
