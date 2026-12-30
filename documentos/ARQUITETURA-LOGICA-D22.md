# ÍMPETO — retomada após queda do processo

29/12/2026. Candidato `0.1.0-d22.candidate.1`.

A missão só avança quando o ÍMPETO possui prova correlacionada. A bancada deixa o coordenador morrer entre o commit do Executor e a confirmação no journal, reabre os bancos e exige confirmação do encerramento e expiração real do lease antes da recuperação.

## Regras

| Regra | Decisão |
|---|---|
| Aprovação | Prévia não é autorização; DAG em cadeia registrado e carteira aprovada. |
| Queda | 2 succeeded; task-003 dispatching, 5 pending; reserva 3 pendente. |
| Reconciliação | Confirmar parada, aguardar lease, abandonar reserva sem reembolso. Lookup antes de novo despacho. |
| Conclusão | 8 succeeded, uma tentativa por tarefa; 10 ticks, 8 settled/1 abandoned/1 deferred. |

## Fluxograma

![Fluxo D22](diagramas/D22-logica.png)

[DOT](diagramas/D22-logica.dot) — [Mermaid](diagramas/D22-logica.mmd).

## Estados e fronteiras

| Componente | Responsabilidade |
|---|---|
| core.py | journal/controls: comando, tentativa, lease, estado. Reconciliar antes de novo efeito. |
| portfolio.py / budget.py | 10 reservas: nenhuma devolvida; fechamento só com carteira e orçamento coerentes. |
| activation.py | Sessão durável; 2 + 1 + 1 + 6 ticks; retomar exige autorização. |
| Tela D14 (maquete) | Exibir estado dispatching, lease ativa, reserva pendente, consulta adiada e concluído; não confundir pausa com falha. |

## Sequência de retomada

| Fase | Evidência |
|---|---|
| Gate | Diagnóstico e prévia de objetivo/DAG; aprovação explícita; nenhum recibo/registro de tradução. |
| Ticks 1–2 | Duas tarefas verificadas; pausa; coordenador fecha os bancos e sai. |
| Tick 3 | Executor grava o recibo de task-003; coordenador encerra com exit 73 antes de registrar a prova. |
| Lease | Reserva 3 em aberto; missão dispatching; confirmação de parada exigida e espera real de 60 s. |
| Tick 4 | Reserva 3 abandonada sem reembolso; lookup indisponível injetado, reserva 4 deferred. |
| Ticks 5–10 | Lookup da tarefa 3; concluir tarefas 4–8; carteira fechada; histórico idêntico, sem replay. |

Escopo: leitura estática de a.txt em fixture própria, cadeia de oito tarefas, máximo de uma tentativa por tarefa, limite de dez reservas, prazo de missão de 300 s. A raiz Windows exige autorização local e identidade NTFS conforme D21; sem fallback. Nenhuma escrita no alvo, shell, rede operacional, busca dinâmica, nova capacidade, schema ou migração.

187/187 (183 anteriores + 4 novos). 416/416 testes locais (412 regressões D21 + 4 casos novos do ÍMPETO), três verificações D0 de formato. Ensaio POSIX em processos separados: 8 critérios/6 capacidades, 8 traduções/recibos/journals, 10 ticks. Windows real (CI 52577969251, Python 3.12): aprovado, mesmos 8 critérios, 6 capacidades, 8 traduções, 8 recibos, 8 journals, 10 ticks e zero reexecuções. O laboratório não homologa produção.

[Execução nativa do laboratório](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52577969251). Commit testado do coordenador: `15d9af7423dbf49cb8c5b4335a05e2cb2e56c043`. EXEGESE `49231e8f723c7f94d8e74f68b6fac600c7d00434` e Executor `f3e32957fd84d12eece4b5bf226f49f2b0311555`, fixados no workflow.

Não foi alterado nenhum núcleo de produção, schema, prova comum ou lógica de critérios. A bancada não prova tolerância a falta de energia, corrupção de SQLite ou concorrência externa. O lookup indisponível foi injetado deliberadamente; a morte do processo foi real. BIM/CAIN/Gerente, GUI funcional, macOS e instalação no PC do usuário ainda não homologados.

Próximo gate: Integrar a supervisão de eventos já existente no cenário Windows e verificar pausa, revogação e cancelamento sem duplicação de trabalho.
