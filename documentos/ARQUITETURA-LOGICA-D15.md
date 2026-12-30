# ÍMPETO — revisão lógica D15

**0.1.0-d15.candidate.1**. Suplemento de D14, não expansão funcional.

D13 podia transformar uma falha de observação em busca esgotada, além de descartar uma prova válida cujo valor não satisfez a meta. D15 separa o resultado do adaptador da decisão sobre o objetivo e mantém a evidência negativa válida no journal.

## Decisão

| Condição | Decisão |
|---|---|
| Prova válida, critério satisfeito | succeeded: guardar recibo e evidência; liberar dependências. |
| Prova válida, critério não satisfeito | failed: guardar recibo de operação bem-sucedida e evidência; bloquear descendentes e continuar independentes. |
| Recibo explícito sem efeito | failed, blocked ou cancelled conforme retorno correlacionado; guardar recibo, não inventar evidência. |
| Efeito desconhecido ou prova inválida | uncertain: manter recibo correlacionado se compatível; nunca guardar prova inválida como verificada. |
| Prazo esgotado | Recibo verificado fora do prazo fica failed, com evidência e motivo; não conclui a meta. |
| Busca delimitada | match comprovado encerra; ausência de match e todos selecionados observados = exhausted; falha/indeterminação sem match = blocked. Listagem vazia comprovada é esgotamento. |

## Fluxograma

```mermaid
flowchart TB
  a["Receber retorno do Executor"]
  b["Recibo correlacionado<br/>e prova válida?"]
  c["Estado explícito sem efeito?"]
  d["Critério e prazo<br/>satisfeitos?"]
  e["succeeded<br/>Guardar prova"]
  f["failed<br/>Guardar prova negativa"]
  g["failed / blocked / cancelled<br/>Guardar recibo válido"]
  h["uncertain<br/>Não inventar prova"]
  i["Reavaliar DAG e busca<br/>Continuar independentes"]
  a --> b
  b -->|sucesso observado| d
  b -->|demais retornos| c
  d -->|sim| e
  d -->|não| f
  c -->|sim| g
  c -->|não / incerto| h
  e --> i
  f --> i
  g --> i
  h --> i
```

## Casos

| Caso | Resultado |
|---|---|
| Observação negativa | Arquivo a.txt tem 5 bytes; critério exige 9. Recibo succeeded, tarefa failed, prova retida. Uma tarefa independente de b.txt pode seguir. |
| Busca incompleta | Após lista verificada, a.txt desaparece e b.txt não corresponde. A busca fica blocked; não declarar exhausted. |
| Busca sem match | Cada candidato observado e nenhum corresponde: exhausted dentro do conjunto selecionado. Não afirma ausência absoluta na raiz. |
| Continuidade | Retomada usa o journal e lookup existentes. Um resultado explicitamente incerto bloqueia descendentes; o restante da fila segue somente se independente. |

## Telas D14
Na Central de missão, status global e status da tarefa continuam distintos. Mesa lógica mostra causa, dependências e resultado. Provas e experiência mostram o recibo da leitura negativa sem afirmar objetivo concluído. Nenhuma nova tela.

## Limites
Recibos e estados terminais antigos não foram migrados nem reabertos; histórico D13 mantido. Se perfil estrito do Executor recusa um critério antes de devolver prova, ÍMPETO não tem uma observação negativa válida para preservar. A busca esgotada se limita às alternativas selecionadas, não a arquivos excluídos por orçamento ou nome.

## Código
core.py: verified, classify_outcome, run; discovery.py: expand; proof.py; testes/test_integracao_d15.py

[Word com desenho](ARQUITETURA-D15.docx) · [Arquitetura e maquetes D14](ARQUITETURA-D14.docx) · [Evidência D15](VERIFICACAO-D15.md)
