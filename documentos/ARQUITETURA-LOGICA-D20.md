# ÍMPETO — arquitetura lógica D20

29/12/2026. Candidato `0.1.0-d20.candidate.1`.

Validar uma proposta de tarefa contra o objetivo autorizado antes de apresentá-la. O ciclo de execução existente passa pelo mesmo gate de registro, preserva o orçamento e só termina com prova.

## Decisão e invariantes

| Regra | Decisão |
|---|---|
| Prévia | Comparar IDs, escopo e dependências; derivar plano local e comparar capacidade, entradas, versão, verificador, pré/pós-condições e timeout. |
| Proposta | Prévia não registra; aprovação explícita ainda obrigatória. Divergência é rejeitada antes da apresentação, sem despacho. |
| Continuidade | Invalid não representa indisponibilidade. Retomar carteira exige aprovação e mantém contagem de ticks e registros persistidos. |

## Fluxo de decisão

![Fluxo D20](diagramas/D20-logica.png)

Fontes [DOT](diagramas/D20-logica.dot) e [Mermaid](diagramas/D20-logica.mmd).

## Aceitação e homologação

397/397 testes locais (384 anteriores + 13 novos); dez dos treze casos falhavam na D19. Três verificações D0 de formato também aprovadas. 182/182 testes (177 anteriores + 5 novos); 4/5 casos novos não passavam na D19.

Ensaio real IPC: nove critérios estáticos, sete capacidades de leitura, uma semente de listagem. Aprovação explícita; pausa com três tarefas concluídas, reabertura de SQLite, retomada até nove; nove traduções, nove recibos e nove registros de journal; nova retomada não repete trabalho; arquivo intacto. Serviço de relógio D12: finished / 1 poll / completed / 1 passo reservado.

| Perfil | Resultado |
|---|---|
| IPC real, perfil estático | 9 critérios / 7 capacidades; 3 + 6 ticks; 9 provas; sem replay. |
| Serviço por relógio | Lab D12: finished, 1 poll, completed, 1 reserva. Não é daemon instalado. |
| Portabilidade e integrações | Windows recusado neste host; macOS, BIM e CAIN não homologados. |
| Interface | D14: telas desenhadas; APIs de domínio testadas, GUI pendente. |

## Correspondência das telas D14 e API real

| Área desenhada | Backend existente |
|---|---|
| Central de missão | report, Portfolio, activation; pausa e retomada reais. |
| Mesa lógica | preview_objective, plan; rejeição de caminho, capacidade e verificador divergentes. |
| Provas e experiência | journal, proof, experience; evidências correlacionadas. |
| Limites e controle | service_panel, budget, activation; autorização e revisão D13. |

Nenhuma tela implementada nesta rodada; manter maquetes e contratos D14.

## Limites e próximo gate

Linux/POSIX de laboratório, não instalação homologada. Sonda Windows nativa recusada neste host (exit 2, executed=false, homologated=false); macOS, Windows real, BIM e CAIN reais não homologados. Sandbox permanece API separada, não RPC. Maquetes D14 não são GUI funcional. Sem expansão de efeitos, APIs, capacidades, esquema ou bancos; sem migração nem alteração de histórico terminal. Hash não é assinatura nem prova contra adulteração arbitrária do banco.

Validar estes mesmos gates em cliente e ambiente reais, sem acrescentar funções.

Código: ipc.py: preview_objective; core.py: plan, command_matches (reuso). Testes: `testes/test_integracao_d20.py`.
