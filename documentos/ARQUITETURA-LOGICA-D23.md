# ÍMPETO — proatividade e supervisão de eventos

29/12/2026. Candidato `0.1.0-d23.candidate.1`.

O ÍMPETO passa a conferir a regra em cada reserva de orçamento, não apenas no início da sessão. Quando uma regra é revogada ou uma carteira chega ao estado terminal, reconcilia evento e ativação ociosos sem emendar novas tarefas, alterar provas ou devolver orçamento.

## Regras

| Regra | Decisão |
|---|---|
| Admissão | Sinal deduplicado ou relógio; regra aprovada fixa carteira e cota. |
| Cada reserva | Gate transacional: regra ativa e evento running, custo antes de despachar. |
| Revogação | Não reservar novo tick; preservar quantum admitido. Fechar sessão ociosa revogada. |
| Cancelamento | Encerrar eventos terminais sem novo poll. Aguardar reserva/owner pendentes. |

## Fluxograma

![Fluxo D23](diagramas/D23-logica.png)

[DOT](diagramas/D23-logica.dot) — [Mermaid](diagramas/D23-logica.mmd)

## Estados e fronteiras

| Componente | Responsabilidade |
|---|---|
| events.py | Reconciliar metadados ociosos; distinguir revoked, closed e running. |
| budget.py | Gate dentro de BEGIN IMMEDIATE por reserva; sem reembolso ou nova reserva revogada. |
| local_service.py | Atualizar relatório a cada poll; não encobrir inflight; fechar evento terminal sem poll extra. |
| ServicePanel / tela D14 | CLI/JSON existente: revisão CAS, autorização, polls, estado e motivo; maquete gráfica ainda não ligada. |

## Cenários

| Evento | Resultado |
|---|---|
| Sinal / pausa | 8 recibos, 8 reservas e 8 polls. Sinal duplicado ignorado; painel para após 1; retomada autorizada da mesma ativação conclui 8; fila terminal fechada. |
| Relógio | 3 recibos, 3 reservas. Sem execução antes de not_before; evento clock-once único; número de polls depende do relógio. |
| Revogação | 1 reserva já admitida; nenhuma reserva nova sob regra revogada. Dois eventos revogados; nova regra aprovada conclui os 2 restantes, total 3. |
| Cancelamento | 1 recibo verificado preservado; 2 tarefas canceladas; evento fechado sem despacho adicional. |

Somente fixtures criadas pela bancada, seis capacidades estáticas já existentes, perfis locais explícitos POSIX e Windows NTFS. Eventos não contêm instruções: a regra fixa carteira, fonte/tipo ou instante, cota, quantum e limite. O rótulo de origem é local confiável, não autenticação de rede. Sem daemon instalado, auto-start, escrita no alvo ou capacidade nova.

194/194 (187 anteriores + 7 novos). 423/423 testes locais (416 anteriores + 7 novos no ÍMPETO; quatro casos reproduziram falhas na D22), três verificações D0. POSIX: quatro cenários, 17 critérios autorizados, 15 recibos e traduções, 15 reservas, duas tarefas canceladas, zero reexecução. CI Windows 52585636131 aprovada, mesmos quatro cenários. Regressão do ensaio D22 no Windows aprovada: 8 recibos, 10 ticks, recuperação por consulta sem reexecução.

[CI Windows D23](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52585636131), commit ÍMPETO `125b83147719b3c83f4ce85ad28a641c7c263bf9`, EXEGESE `3e673aeb1e44ba7d2188605eb0655da645235c5c` e Executor `72f6e0a68236e285b4d52f2b8eacba8b4c224cdb`. Código dos pares fixados no workflow.

Revogar impede reservas seguintes, não interrompe o quantum já admitido nem cancela a missão. Cancelar é comando cooperativo separado. Uma reserva pendente ou proprietário presente impede fechamento automático. Não há homologação de produção, GUI funcional, macOS ou BIM/CAIN/Gerente; testes não equivalem a tolerância a falha elétrica/concorrência arbitrária.

D24: ligar as maquetes D14 ao estado real e controles locais existentes, começando por painel operacional, interpretação e recibos; não criar capacidades adicionais.
