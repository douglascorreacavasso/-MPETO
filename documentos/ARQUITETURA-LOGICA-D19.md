# ÍMPETO — coerência de prova D19

**0.1.0-d19.candidate.1**. Suplemento D14–D18.

A decisão de concluir uma missão depende de uma prova lógica válida, não somente de um recibo que satisfaz o schema. A D19 recusa contradições temporais e declarações incoerentes antes de promover a tarefa.

## Invariantes

| Regra | Decisão |
|---|---|
| Cronologia | Início ≤ fim em instantes com fuso; frações decimais além dos microssegundos comparadas sem arredondar. Horários iguais são válidos. |
| Prova positiva | Identidade, digest, verificador, estado e evidência física coerentes (D15), além da cronologia. |
| Sem prova | No perfil de laboratório, efeito none ou unknown, evidência ausente, nenhum hash/check e verificação não passed. Não equivale a sucesso nem a certeza sobre efeito desconhecido. |
| Trânsito IPC | Validar correlação e prova ainda na entrada do cliente; resultado inválido não é tratado como resultado certo nem como ausência de recibo. |
| Decisão de tarefa | Classificar retorno inválido como uncertain sem recibo/evidência aceita. Dependentes não são liberados. Retorno failed coerente continua falha conhecida. |
| Prazo | O prazo da missão ainda é avaliado pelo instante de recebimento local, com limites D15–D18. A cronologia interna do recibo não demonstra que o prazo foi cumprido. |

## Fluxo

```mermaid
flowchart TB
  a["Recibo e evidência recebidos"]
  b{"Identidade, cronologia e<br/>prova/ausência coerentes?"}
  c["uncertain: não aceitar prova<br/>não liberar dependentes"]
  d{"status succeeded?"}
  e["Verificar critério e prazo local"]
  f["Classificar falha/bloqueio/<br/>cancelamento ou incerteza"]
  g["Persistir decisão e reduzir fila"]
  a --> b
  b -->|não| c
  b -->|sim| d
  d -->|sim| e
  d -->|não| f
  e --> g
  f --> g
  c --> g
```

## Telas D14
Central de missão e Recibos D14: distinguir falha conhecida de retorno incoerente/uncertain. Sem nova tela.

## Limites
Não reabre nem migra históricos terminais anteriores. A verificação temporal testa só consistência interna, não sincronização/autenticidade do relógio; não cria garantia de prazo físico ou de efeito. Mantém regras de retomada D17–D18.

## Código
core.py: classify_outcome; ipc.py: _entry; proof.py compartilhado; testes/test_integracao_d19.py.

[Word com desenho](ARQUITETURA-D19.docx) · [Maquetes D14](ARQUITETURA-D14.docx) · [Verificação](VERIFICACAO-D19.md)
