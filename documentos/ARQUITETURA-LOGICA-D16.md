# ÍMPETO — revisão lógica D16

**0.1.0-d16.candidate.1** — complemento D14/D15.

A missão deve ser coerente antes do registro, e a fila deve concluir todas as transições internas possíveis antes de devolver o controle. D16 corrige esse comportamento sem acrescentar capacidades.

## Invariantes

| Regra | Decisão |
|---|---|
| Tamanho exato × limite | a.txt exige 9 bytes e no máximo 8. Incompatível. Dois tamanhos exatos diferentes também são incompatíveis. |
| Digest exato | Dois SHA-256 iguais a valores diferentes no mesmo caminho não descrevem um objetivo conjunto. |
| Mínimo de bytes | 3 ocorrências de “é” precisam de pelo menos 6 bytes UTF-8; não cabem em 5. Contagens de linhas e palavras dão limites inferiores conservadores. |
| Compatibilidade | 5 bytes e no máximo 5 são compatíveis. Caminhos distintos são independentes. IDs, ordem, critérios e capacidades continuam intactos. |
| Planejamento | Um ID por critério, mesmo algoritmo de DAG, prioridades e autorização. Recusar a missão contraditória antes de persisti-la. |
| Redução da fila | Propagar bloqueio até o ponto fixo. Reconciliar despacho pendente primeiro; entre aptas, maior prioridade e menor ID; nenhum quantum adicional para fechar bloqueios. |
| Parada e prova | Reduzir a busca antes de avaliar novo despacho. Match comprovado mantém sucesso após cancelamento; sem match, observações completas esgotam. Prazo/cancelamento bloqueia novas ondas. |
| Retomada | Se cair entre recibo e decisão da descoberta, phase ainda não resolvida é paused; retomada explícita reduz a prova persistida sem nova leitura. |

## Fluxo

```mermaid
flowchart TB
  a["Missão autorizada + critérios"]
  b{"Critérios, capacidades,<br/>orçamento válidos?"}
  c{"Contradição necessária<br/>no mesmo caminho?"}
  d["Recusar registro"]
  e["DAG acíclico + prioridades<br/>registrar tarefas"]
  a --> b
  b -->|não| d
  b -->|sim| c
  c -->|sim| d
  c -->|não| e
```

## Redução da fila e seleção

```mermaid
flowchart TB
  a["Journal durável<br/>+ fase da busca"]
  b["Reduzir match / esgotamento<br/>sem nova I/O"]
  c{"Missão terminal?"}
  d{"Cancelar ou prazo<br/>esgotado?"}
  e["Fechar pendentes; despacho<br/>sem recibo = uncertain"]
  f["Reduzir bloqueios transitivos<br/>até ponto fixo"]
  g{"Quantum e tarefa apta?"}
  h["Pausar se restar trabalho;<br/>fechar se todos terminais"]
  i["Escolher: reconciliação,<br/>prioridade, ID; despachar"]
  j["Relatório final<br/>por estado organizado"]
  k["Persistir retorno D15"]
  a --> b
  b --> c
  c -->|sim| j
  c -->|não| d
  d -->|sim| e
  e --> j
  d -->|não| f
  f --> g
  g -->|não| h
  h --> j
  g -->|sim| i
  i --> k
  k --> a
```

No fim do quantum, fechar dependências sem nova I/O; se houver trabalho independente, pausar. Match já confirmado vence cancelamento recebido durante a leitura, mas leitura tardia não comprova objetivo. A nova onda só é aberta quando autorizada pelo tempo e stop.

## Telas D14
Central de missão e Mesa lógica D14: a fila mostra blocked imediatamente após reduzir a cadeia. Na busca, status de missão deriva da fase resolvida, não de quantidade de leituras. Nenhuma tela nova.

## Limites
Critérios estáticos são conjuntivos, não uma sequência temporal. A verificação de compatibilidade é necessária, não suficiente; não garante que o arquivo permaneça imutável entre observações. Contrato, bancos, estados históricos e provas D15 não foram migrados. Missões antigas contraditórias são recusadas ao replanejar; relatório já gravado não é reescrito. O cancelamento descrito é o loop Impeto.run; recuperação da carteira continua com suas regras existentes.

## Código
core.py: plan, report, _reduce_dependencies, _settle, run; discovery.py: expand; goal_logic.py; testes/test_integracao_d16.py

[Word com desenhos](ARQUITETURA-D16.docx) · [Arquitetura e maquetes D14](ARQUITETURA-D14.docx) · [Verificação](VERIFICACAO-D16.md)
