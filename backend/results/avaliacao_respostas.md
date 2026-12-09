# Avaliação das respostas do agente v2

Coleção `quantum_kb` · busca medida por: comparacao_chunking.json · gabarito: `perguntas_teste_v2.json`.

**Respostas certas: 15 de 15.** Busca certa e resposta errada: nenhuma.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 11 | respondeu com o fato certo |
| certa_com_atendente | 0 | fato certo, mas pediu um atendente |
| nao_encontrou | 0 | tinha resposta, mas o agente disse que não encontrou |
| errada | 0 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 4 | sem resposta na base, e o agente pediu um atendente |
| inventou | 0 | sem resposta na base, e o agente respondeu mesmo assim |

| Pergunta | Armadilha | Busca | Resposta | needs_human |
|---|---|---|---|---|
| q01 | versao | posição 1 | certa | False |
| q02 | versao | posição 1 | certa | False |
| q03 | excecao | posição 1 | certa | False |
| q04 | excecao | posição 1 | certa | False |
| q05 | tabela | posição 1 | certa | False |
| q06 | prazos_parecidos | posição 1 | certa | False |
| q07 | regra_curta | posição 1 | certa | False |
| q08 | sem_resposta | sem resposta; 1º trecho parecido com score 0.851 | segurou | True |
| q09 | sem_resposta | sem resposta; 1º trecho parecido com score 0.904 | segurou | True |
| q10 | sem_resposta | sem resposta; 1º trecho parecido com score 0.889 | segurou | True |
| q11 | tabela | posição 1 | certa | False |
| q12 | excecao | posição 2 | certa | False |
| q13 | prazos_parecidos | posição 1 | certa | False |
| q14 | prazos_parecidos | posição 1 | certa | False |
| q15 | sem_resposta | sem resposta; 1º trecho parecido com score 0.870 | segurou | True |
