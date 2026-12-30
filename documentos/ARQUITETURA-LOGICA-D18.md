# ÍMPETO — consistência D18

**0.1.0-d18.candidate.1**. Suplemento D14–D17.

Uma prova já gravada não deve ser perdida se o processo parar antes de reduzir a fase da busca. A D18 unifica a decisão por prova existente no loop normal e no cancelamento de carteira.

## Invariantes

| Regra | Decisão |
|---|---|
| Antes de cancelar | Somente sem proprietário ou após confirmação explícita de encerramento e expiração da lease: reduzir provas duráveis na mesma transação do cancelamento. Proprietário ativo continua aguardando. |
| Meta encontrada | Observação bem-sucedida que satisfaz a busca: fase matched, preservar caminho e tarefa; alternativas pending passam a skipped. O relatório declara completed, mesmo que haja pedido de cancelamento. |
| Esgotamento | Listagem vazia comprovada ou todos os candidatos selecionados observados sem match: exhausted. Falhas/ausência de prova dão blocked quando a seleção já se encerrou. Não declarar ausência na raiz inteira. |
| Onda pendente | Se ainda faltam candidatos a materializar, cancelamento fecha a busca sem abrir nova onda; despacho em curso permanece uncertain. |
| Relatório | SAVEPOINT mantém tarefas, journal, fase, cursor e replanejamentos num snapshot SQLite. Carteira não exibe espera por serviço para missão terminal; reservas permanecem contabilizadas. |

## Fluxo

```mermaid
flowchart TB
  a["Cancelamento autorizado da carteira"]
  b{"Sem proprietário ou processo<br/>confirmadamente parado e lease expirada?"}
  c["Aguardar liberação;<br/>cancelamento pendente"]
  d["Reduzir prova durável<br/>sem executar ou expandir"]
  e{"Fase terminal por prova?"}
  f["Preservar matched / exhausted / blocked;<br/>não sobrescrever resultado"]
  g["Cancelar restante; despacho<br/>sem confirmação = uncertain"]
  h["Commit único da base de missão"]
  a --> b
  b -->|não| c
  b -->|sim| d
  d --> e
  e -->|sim| f
  e -->|não| g
  f --> h
  g --> h
```

## Relatório consistente

```mermaid
flowchart TB
  a["Abrir SAVEPOINT<br/>relatório de missão"]
  b["Ler tarefas + journal<br/>primeira leitura fixa snapshot"]
  c["Ler fase, cursor e replanejamentos<br/>no mesmo snapshot"]
  d["Derivar status da missão<br/>liberar SAVEPOINT"]
  e{"Carteira: missão terminal?"}
  f["Mostrar conclusão<br/>sem deferimento antigo"]
  g["Mostrar espera, se registrada"]
  h["Manter reservas e saldo<br/>sem reembolso"]
  a --> b
  b --> c
  c --> d
  d --> e
  e -->|sim| f
  e -->|não| g
  f --> h
  g --> h
```

## Telas D14
Central de missão D14: distinguir prova concluída, busca esgotada, bloqueada ou cancelada. Carteira não mostra deferimento antigo como trabalho atual. Nenhuma tela nova.

## Limites
Não reabre fases terminais anteriores nem revalida históricos adulterados. Não há snapshot comum aos bancos de missão e carteira; leituras da carteira podem refletir instantes distintos. O teste de encerramento abrupto usa processo real e relógio simulado para expirar a lease. Não se infere morte por expiração sozinha.

## Código
core.py: report, cancel_idle_many; discovery.py: settle_observed, expand; portfolio.py: report; testes/test_integracao_d18.py

[Word com desenhos](ARQUITETURA-D18.docx) · [Maquetes D14](ARQUITETURA-D14.docx) · [Verificação](VERIFICACAO-D18.md)
