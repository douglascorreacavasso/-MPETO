# ÍMPETO — Arquitetura de software e especificação funcional

**Design v0.1.0-draft.1 | 28/12/2026 | Estado: design original (D0); implementações parciais D1/D2/D3/D4/D5 abaixo.**

## 1. Propósito e fronteiras

ÍMPETO é um componente de iniciativa, volição computacional e persistência orientada a objetivos, não uma inteligência geral nem simulação de emoções. Uma ativação de missão com escopo, orçamento, objetivos e política explícitos permite trabalhar sem novo comando a cada etapa. Deve concluir somente com evidência; se realmente não puder avançar, registrar por que e seguir com tarefas independentes. Se todos os caminhos válidos se esgotarem, fechar incompleta ou bloquear e pedir exatamente o que falta.

### Requisitos funcionais

| ID | Requisito verificável |
|---|---|
| I-F01 | Registrar missão e seus critérios de conclusão mensuráveis, recursos, capacidades e consentimento. |
| I-F02 | Ler exclusivamente inventário e estados autorizados; descobrir tarefas necessárias, não objetivos arbitrários fora do escopo. |
| I-F03 | Construir DAG de objetivos e subtarefas com dependências, restrições e evidências de conclusão; detectar ciclos e impedimentos. |
| I-F04 | Selecionar tarefa viável por prioridade, urgência, valor esperado, dependências, custo, risco e histórico; justificar escolha. |
| I-F05 | Acionar EXEGESE, Gerente ou adaptador autorizado; nunca emitir comandos arbitrários fora do contrato. |
| I-F06 | Acompanhar recibos reais, validar critérios e reabrir objetivo se fato contraditório autorizado for registrado. |
| I-F07 | Recuperar após falha/reinício sem perder estado e sem repetir ações ambíguas; reconciliar lease expirado. |
| I-F08 | Replanejar diante de falhas; detectar tentativas repetidas por assinatura semântica, limitar orçamento e propor alternativa por MÉTIS/CAIN. |
| I-F09 | Pausar/cancelar por política e entregar relatório do que foi realmente concluído, pendente, bloqueado e descartado. |
| I-F10 | Aprender com recibos verificados de forma isolada por projeto/receptor; registrar evidência e versão da estratégia. |
| I-F11 | Antecipar defeitos somente dentro do escopo: falta de dependência, recurso insuficiente, regressão, prazo; criar subtarefa candidata justificada. |
| I-F12 | Respeitar a alocação do Gerente, regras do proprietário e controles de risco; nunca ampliar a autorização. |

## 2. Arquitetura de componentes

```mermaid
flowchart TB
    UI["Studio / CLI / BIM"] --> API["API local autenticada"]
    API --> Gate["Mission Gate: contrato, consentimento, escopo"]
    Gate --> Store[("Mission Store / SQLite")]
    Store --> Observe["Observador: estados, recibos, capacidades"]
    Observe --> DAG["Grafo de objetivos e dependências"]
    DAG --> Select["Política: seleção e orçamento"]
    Select --> Plan["Replanejador: baseline / MÉTIS / CAIN"]
    Plan --> Dispatch["Despachante: EXEGESE / Gerente"]
    Dispatch --> Peer["Executor por contrato"]
    Peer --> Reconcile["Reconciliação e verificador"]
    Reconcile --> Store
    Reconcile --> Memory[("Experiência isolada")]
    Memory --> Select
    Gate --> Control["Pause / cancelar / bloqueio"]
    Control --> Store
    Store --> Audit[("Ledger e checkpoints")]
```

| Módulo | Responsabilidade | Não faz |
|---|---|---|
| mission_gate | valida escopo, critérios, orçamento, política, autoridade por identificador | não interpreta texto livre |
| observer | lê sinais/tickets/inventário autorizado, freshness e hashes | não varre discos, serviços ou redes indiscriminadamente |
| task_graph | dependências, necessidade e relações missão→tarefa→prova | não marca conclusão por opinião |
| selector | política determinística inicial, pontuação auditável, aging e recursos | não despacha fora da autorização |
| planner | desdobra subtarefas por regras/receitas e consulta alternativas | não realiza ação de domínio |
| dispatcher | envelopes, lease/fencing, chaves idempotentes, integração com Gerente/EXEGESE | não executa shell |
| verifier | critérios independentes, integridade e proveniência de recibos | não aceita sucesso autoatribuído |
| memory | episódios, grafo, reputação/estimativas de estratégias | não mistura bases nem promove pesos sem prova |
| supervisor | watchdog, heartbeat, pause, cancelamento, recovery e backoff | não persiste execução sem autorização de retomada |
| audit | registros append-only e exportação com dados mínimos | não guarda segredos |

## 3. Fluxograma operacional

```mermaid
flowchart TD
    S["Iniciar missão autorizada"] --> R["Ler estados e recuperar checkpoints"]
    R --> V{"Objetivos satisfeitos por provas?"}
    V -- Sim --> C["Verificar critérios e concluir"]
    V -- Não --> T["Identificar objetivo/subtarefa pendente"]
    T --> A{"Há ação autorizada e recursos?"}
    A -- Não --> O{"Outra tarefa independente viável?"}
    O -- Sim --> T
    O -- Não --> B["Bloquear ou concluir incompleta; razão explícita"]
    A -- Sim --> P["Selecionar plano e pedir contrato"]
    P --> E["EXEGESE → Executor / Gerente"]
    E --> J{"Recibo confirmado?"}
    J -- Incerto --> K["Reconciliar efeito; não reenviar"]
    K --> R
    J -- Sim --> Q{"Critério de etapa passou?"}
    Q -- Sim --> H["Checkpoint + experiência validada"]
    H --> R
    Q -- Não --> F["Registrar falha / hipótese / assinatura"]
    F --> U{"Alternativa segura e orçamento?"}
    U -- Sim --> Z["MÉTIS / CAIN / outra capacidade"]
    Z --> P
    U -- Não --> O
```

Pause/cancel atua em cada fronteira; leases pendentes são reconciliadas. A ação que já produziu efeito não é automaticamente revertida; usar plano de compensação autorizado.

## 4. Modelo de dados proposto

SQLite (WAL, migrações transacionais, backup lógico e integridade); grafo lógico pode ser SQLite tabelas/arestas inicialmente. Cada instância tem diretório próprio por receptor e projeto:

| Entidade | Campos principais |
|---|---|
| missions | mission_id, owner_scope, objective_hash, policy_ref, budget_total, budget_used, state, version, created, updated |
| goals | goal_id, mission_id, goal_text, predicate_id, mandatory, state |
| tasks | task_id, goal_id, parent_id, capability_need, state, priority, attempts, next_eligible, payload_hash |
| dependencies | task_id, requires_task_id, condition |
| leases | task_id, worker_id, fencing_token, expires_at, idempotency_key |
| attempts | attempt_id, task_id, contract_hash, strategy_id, budget_delta, outcome, receipt_ref |
| receipts | receipt_id, contract_hash, result_hash, verification_state, signature_ref, source_ref |
| observations | observation_id, source_id, source_sha256, observed_at, expires_at, fact, confidence |
| experience | episode_id, project_id, situation_signature, policy_version, action, outcome, proof_ref |
| learning_edges | from_node, to_node, type, count, evidence_ref, validity |
| policies | policy_id, version, selection_weights, model_artifact_ref, state |
| ledger | event_id, previous_hash, event_hash, kind, entity_id, payload_hash, time |

Unique: mission_id+task id; per-scope idempotency; immutable receipt references. Transactions combine event, state and time budget; event log independently replays history. Migration and rollback preserve previous versions, no deletion of private profiles.

## 5. Política de iniciativa e seleção

Primeira baseline: ações prontas = dependências verificadas ∧ capacidade disponível/fresca ∧ escopo/consentimento ∧ budget ∧ risco permitido. Só depois calcular score normalizado:

`score = wP*prioridade + wU*urgencia + wV*valor + wA*espera - wC*custo - wR*risco - wF*falhas_repetidas`

Os pesos são hipótese de projeto, calibrados em bancada. Regras eliminatórias precedem score; nenhuma pontuação supera uma negativa de autorização. Aging evita starvation; teto de paralelismo vem do Gerente. Dependências são resolvidas topologicamente. Missão de prioridade maior não interrompe arbitrariamente uma ação não cancelável.

Os gatilhos de "pulsos" são eventos: mission_added, state_changed, timer_due, receipt_arrived, capability_changed, budget_exhausted, pause_requested, retry_eligible. Debounce, cooldown, limites e backpressure evitam loops. Nenhuma ação se baseia apenas em tempo sem estado fresco.

## 6. Aprendizado e integração cognitiva

- R1: política explícita e grafo de decisões; episódios validados com estado, decisão, alternativa, custo, recibo e resultado.
- R2: estatística/estimativas contextualizadas e ranking de estratégias; separar falhas de infraestrutura, de contrato e de solução.
- R3: modelo pequeno opcional para escolha/ranking, treinado em experiências autorizadas; divisão por projeto/família/tempo; comparar baseline e controle não treinado; drift e rollback. Guardar pesos, versão e dataset manifest próprios.
- R4: CAIN como proposta criativa experimental quando baseline esgotada, não executa diretamente. MÉTIS replaneja ações simbólicas; MNEMOS opcional transfere artefato autorizado, não mescla bases.
- Geração de novas tarefas é distinta da geração de nova estratégia: objetivo e critério devem derivar de missão autorizada; proposta inédita precisa ser validada e útil. Não usar sucesso autoatribuído como recompensa.

## 7. API local e interfaces

Proposta HTTP loopback autenticada (versão /v1), CLI independente e barramento do Gerente. POST /missions (valida mission.schema.json); POST /missions/{id}/start, /pause, /resume, /cancel; GET /missions/{id}, /tasks, /ledger; POST /receipts (valida result.schema.json e proveniência); GET /capabilities (contrato local); POST /proposals (candidata, sem execução). Todas as mutações idempotentes e escopadas. Token efêmero por sessão armazenado fora de logs, autenticação e política separadas.

Studio: Visão geral (objetivos/prioridades/estado), Mesa de Missões (DAG e critérios), Supervisão (worker, leases, GPUs, pausa), Bloqueios (requisitos e decisões), Experiências (grafo, provas e política), Banco de Provas (PTSA, baseline), Configurações (escopo, orçamento, limites e integração). Não apresentar percentuais inventados: progresso = critérios obrigatórios verificados/total, com contagem de bloqueios. Design desktop escuro com vidro e acentos ciano; usabilidade/contraste e modo claro avaliados posteriormente.

## 8. Organização prevista

```text
README.md / index.html / CHANGELOG.md / VERSION
documentos/        # arquitetura, plano, relatórios
contratos/         # esquema compartilhado versionado
programa/impeto/   # domínio, persistence, planning, policy
programa/adapters/ # BIM, EXEGESE, MOTRIZ, CAIN
programa/studio/   # interface local
testes/            # unit, contrato, integração, e2e, negativos
evidencias/        # apenas recibos sanitizados
instaladores/      # receita e manifesto; binários em Releases
```

Dados privados fora da raiz publicada; config e credenciais por referência. Python 3.11+ e SQLite são escolhas candidatas, não irrevogáveis.

## 9. Requisitos não funcionais e limites

Local-first, recuperação durável, isolamento por escopo, precisão de estado e explicação de bloqueio. Teste sem rede de núcleo; recursos limitados, ações independentes prosseguem; telemetria obsoleta impede ação dependente. Dados de missão não são enviados automaticamente a terceiros. Uma lista finita pode fechar; monitoramento contínuo só sob autorização e intervalo definidos, sem startup oculto. Sem execução de terceiros em produção, sem privilégios adicionais, sem alteração de política por aprendizado autônomo. Sem promessa de concluir objetivos impossíveis.

## 10. Relação com o existente

Gerente do BIM tem ciclo automático de ordens explícitas e fila; agente BIM tem tarefas e checkpoints; V3 R15 tem fila de QA delimitada e R24 consultivo. MÉTIS 0.1.0 tem replanejamento simbólico simulado. Integrar por adaptadores/pins, não assumir cobertura geral. Referências: [BIM](https://github.com/douglascorreacavasso/BIM---o-Jarvis), [MOTRIZ](https://github.com/douglascorreacavasso/MOTRIZ-Fabrica-de-Motores), [CAIN Studio](https://github.com/douglascorreacavasso/CAIN-Studio). Nenhuma fonte ou instalação desses projetos é alterada nesta etapa.

## Implementação parcial D1

Planejador determinístico converte critérios conhecidos em tarefas independentes, persiste fila, dispara em ordem e valida recibo e critério antes da conclusão.

R1 parcial (fila finita e estado); R2 parcial (checkpoint/retomada manual); R3 parcial (integração local direta). DAG, lease distribuído, cancelamento, múltiplos nós e BIM ainda pendentes.

```mermaid
flowchart TD
 A[Missão e critérios autorizados] --> B[ÍMPETO: fila persistente]
 B --> C[EXEGESE: comando tipado]
 C --> D[Executor: política local]
 D --> E{Ação permitida?}
 E -->|Sim| F[Leitura real e verificação]
 E -->|Não| G[Falha ou bloqueio]
 F --> H[Recibo e evidência]
 H --> I[ÍMPETO confere critério]
 G --> J[Marca incompleta]
 I --> K{Tarefas restantes?}
 J --> K
 K -->|Sim| B
 K -->|Não| L[Concluída ou incompleta]
```

Cada módulo grava SQLite próprio, sem fusão; callbacks locais e sem transporte externo autenticado.

## Implementação parcial D2

DAG finito validado antes do despacho; opções de prioridade e dependências persistidas, lease SQLite local, journal antes do envio, cancelamento cooperativo e recuperação de recibo ou tentativa limitada.

R1: DAG e prioridade implementados no piloto; R2: lease local, reconciliação em duas fronteiras de processo, cancelamento e orçamento parcial; R3: execução read-only integrada. Ainda falta lease distribuído, relógio monotônico persistente, alteração dinâmica de DAG, falhas em todas as fronteiras, replanejamento por CAIN/MÉTIS, e integração BIM/Gerente.

```mermaid
flowchart TD
 A[Missão autorizada e critérios] --> B[ÍMPETO gera DAG e valida ciclos]
 B --> C[Lease e fila de tarefas prontas]
 C --> D[EXEGESE: interseção de catálogo e comando tipado]
 D --> E[Journal registra comando e tentativa]
 E --> F[Executor: política e predecessores]
 F --> G[Observação read-only e recibo SQLite]
 G --> H{Recibo recebido?}
 H -->|Sim| I[ÍMPETO verifica critério e evidência]
 H -->|Não| J[Consulta por chave e hash]
 J -->|Encontrado| I
 J -->|Ausente e orçamento| E
 J -->|Esgotado| K[Incerteza ou bloqueio]
 I --> L[Atualiza tarefa com token vigente]
 K --> L
 L --> M{Próxima tarefa pronta?}
 M -->|Sim| C
 M -->|Não| N[Concluída, incompleta ou cancelada]
```

Ver [perfil operacional](../contratos/PERFIL-D2.md) e [verificação](VERIFICACAO-D2.md).

## Implementação parcial D3

Descoberta de candidato por listagem comprovada, expansão transacional do DAG, busca por SHA-256 esperado, descarte de hipótese incompatível, redução após localizar o alvo e porta local opcional para ordenação de alternativas.

Planejamento dinâmico limitado à busca de um digest em raiz autorizada. Replanejamento aberto, múltiplos critérios dinâmicos, descoberta recursiva e aprendizado continuam pendentes; não há chamada real CAIN.

```mermaid
flowchart TD
 A[Objetivo de busca e hash autorizado] --> B[ÍMPETO cria tarefa de descoberta]
 B --> C[EXEGESE interpreta listagem]
 C --> D[Executor observa raiz]
 D --> E[Confere recibo e nomes elegíveis]
 E --> F[Proposta opcional de ordenação]
 F --> G{Permutação válida?}
 G -->|Sim| H[Plano persistido]
 G -->|Não| I[Ordem determinística]
 I --> H
 H --> J[Executor confere candidato e hash]
 J --> K{Digest igual ao alvo?}
 K -->|Sim| L[Conclui e dispensa restantes]
 K -->|Não ou erro| M{Ainda há alternativa?}
 M -->|Sim| J
 M -->|Não| N[Incompleta sem falso sucesso]
```

[Perfil D3](../contratos/PERFIL-D3.md) · [Verificação D3](VERIFICACAO-D3.md) · [Portfólio](PORTFOLIO-D3.md).

## Implementação parcial D4

Cliente de workers locais por JSON stdin/stdout, envelope correlacionado ao hash da missão; porta de proposta externa tipada; banco de experiência separado, feedback comprovado e ranking empírico por observações anteriores.

Aprendizado tabular especializado apenas para busca por digest, sem rede neural, generalização ampla, transporte de rede, CAIN real ou escrita em alvos. O programa mantém o ciclo D3 e roda demo D4 com processos reais.

```mermaid
flowchart TD
 M[Missão autorizada] --> I[ÍMPETO: DAG e journal]
 I --> R[Rank de experiência opcional]
 R -.-> P[Porta de proposta tipada]
 P -.-> R
 R --> X[Processo EXEGESE: JSON]
 X --> C[Comando correlacionado]
 C --> E[Processo Executor: política local]
 E --> L[Leitura e recibo independente]
 L --> I
 I --> V{Observação comprovada?}
 V -->|Sim| F[Feedback revalidado em SQLite separado]
 V -->|Não| A[Incerteza ou busca de alternativa]
 F --> R
 A --> I
```

[Perfil](../contratos/PERFIL-D4.md) · [Evidências](VERIFICACAO-D4.md).

## Implementação parcial D5

Descoberta dinâmica de arquivo por ocorrência literal mínima, expansão de tarefas e experiência D4 reutilizada por objetivo textual separado. Hash anterior preservado; zero ocorrências é observação negativa, não falha de execução.

Busca em raiz autorizada, sem recursão; experiência tabular, sem modelo neural ou proposta CAIN real.

```mermaid
flowchart TD
 A[Missão autorizada] --> I[ÍMPETO descobre e prioriza]
 I --> X[EXEGESE interpreta]
 X --> C{Ambíguo?}
 C -->|Sim| H[Alias ensinado e revalidado ou esclarecimento]
 C -->|Não| E[Comando tipado]
 H --> E
 E --> V[Executor política local e evidência]
 V --> T[Telemetria de capacidade]
 V --> R[Recibo para ÍMPETO]
 R --> L[Feedback por objetivo verificado]
 L --> I
```

[Documento Word com diagramas](ARQUITETURA-D5.docx) · [Perfil](../contratos/PERFIL-D5.md) · [Prova](VERIFICACAO-D5.md). A cada revisão de arquitetura, atualizar os fluxogramas e desenhos visuais no Word, não somente texto Mermaid.

## D6 — alterações de arquitetura

Replanejamento por ondas de busca verificável; pool/cursor persistidos, observação e avanço após falha ou não correspondência. Conector CAIN opcional, validado e com fallback.

```mermaid
flowchart TD
    A[Missão e limites autorizados] --> B[Seed: listagem comprovada]
    B --> C[Pool ordenado persistido]
    C --> D[Ativar próxima onda sob lease]
    D --> X[EXEGESE traduz ação tipada]
    X --> E[Executor verifica política e observa duas vezes]
    E --> R[Recibo e evidência]
    R --> V{Critério comprovado?}
    V -->|Sim| F[Concluir e dispensar restantes]
    V -->|Não| W{Onda terminal e pool restante?}
    W -->|Sim| D
    W -->|Não| G[Continuar onda ou fechar incompleto]
    H[CAIN opt-in: sugestão validada] -.-> C
    L[Experiência comprovada] --> C
```


[Documento Word com desenhos D6](ARQUITETURA-D6.docx); fontes [componentes](diagramas/D6-componentes.dot) e [fluxo](diagramas/D6-fluxo.dot). [Perfil](../contratos/PERFIL-D6.md).

## D7 — mudanças de arquitetura

Carteira durável de até 16 missões distintas, alternância round-robin, tratamento de serviço temporariamente indisponível, gate de DAG autorizado e reordenação comprovada da cauda de ondas.

```mermaid
flowchart TD
 A[Lista autorizada de missões] --> P[Portfólio SQLite cursor]
 P --> S[Escolher missão pronta]
 S --> I[ÍMPETO: journal e lease]
 I --> X[EXEGESE / Executor]
 X --> V{Critério verificado?}
 V -->|Não, onda terminal| R[Reordenar somente cauda]
 R --> I
 V -->|Terminal ou quantum| P
 P --> F[Todas terminais: estado agregado]
 H[CAIN opcional / experiência] -.-> R
 G[Prévia DAG EXEGESE] --> K[Gate de aprovação e critérios]
 K --> I
```

[Word](ARQUITETURA-D7.docx), fontes [componentes](diagramas/D7-componentes.dot), [fluxograma](diagramas/D7-fluxo.dot) e [perfil](../contratos/PERFIL-D7.md).

## D8 — mudanças de arquitetura

Política global imutável com reservas anteriores ao despacho, distribuição ponderada por missão e recuperação explícita de reserva pendente; integração opcional do aprendizado/CAIN ao portfólio.

```mermaid
flowchart TD
 A[Carteira autorizada e pesos] --> B{Saldo de passos?}
 B -->|Sim| C[Selecionar menor serviço virtual]
 C --> D[Persistir reserva e cursor]
 D --> E[Serviços e lease por missão]
 E --> F{Retorno confirmado?}
 F -->|Sim| G[Liquidar reserva e atualizar estado]
 F -->|Indisponível| H[Adiar missão sem reembolso]
 F -->|Interrupção inesperada| I[Reserva pendente; recuperar explicitamente]
 G --> B
 H --> B
 B -->|Não| J[Pausar se ainda faltam missões]
```

[Word](ARQUITETURA-D8.docx), fontes [componentes](diagramas/D8-componentes.dot), [fluxograma](diagramas/D8-fluxo.dot) e [perfil](../contratos/PERFIL-D8.md).

## D9 — mudanças de arquitetura

Supervisor cooperativo da carteira com cancelamento durável, prazo relativo e folga estimada; recibos e reservas preservados.

```mermaid
flowchart TD
 A[Carteira autorizada e política] --> B{Cancelamento solicitado?}
 B -->|Sim| C[Propagar flags e preservar recibos]
 C --> D{Reserva ou dono pendente?}
 D -->|Sim| E[Pausar e reconciliar]
 D -->|Não| F[Encerrar sem despacho novo]
 B -->|Não| G[Estimar tarefas e folga]
 G --> H[Escolher menor folga ou peso D8]
 H --> I[Reservar e executar quantum]
 I --> B
```

[Word](ARQUITETURA-D9.docx), fontes [componentes](diagramas/D9-componentes.dot), [fluxograma](diagramas/D9-fluxo.dot) e [perfil](../contratos/PERFIL-D9.md).

## D10 — mudanças de arquitetura

Ativação persistente com cota de ticks, retomada explícita e aprendizado descritivo de duração a partir de recibos verificados.

```mermaid
flowchart TD
 A[Ativação autorizada: ID, teto, quantum] --> B{Sessão aberta e saldo?}
 B -->|Não| C[Encerrar ou relatar sem despacho]
 B -->|Sim| D[Capturar recibos revalidados]
 D --> E[Estimativa por escopo e capacidade]
 E --> F[Prioridade por folga ou pesos]
 F --> G[Consumir tick e reservar passos atomicamente]
 G --> H[Executar quantum e verificar]
 H --> B
 G -->|Interrupção| J[Reserva pendente; recuperar antes de retomar]
```

[Word](ARQUITETURA-D10.docx), fontes [componentes](diagramas/D10-componentes.dot), [fluxograma](diagramas/D10-fluxo.dot) e [perfil](../contratos/PERFIL-D10.md).

## D11 — Ativação por sinais locais e relógio autorizado

ÍMPETO passa a admitir eventos de uma regra pré-autorizada sem pedir nova aprovação a cada poll. A carteira, os limites e as decisões de execução continuam persistentes e auditáveis.

A regra fixa carteira, origem e cotas. Sinal duplicado não cria sessão; relógio libera uma vez. Claim persistente antecede a ativação D10; cada poll processa um chunk e a retomada mantém os limites D8.

SQLite conserva regras, eventos, sessões e reservas. Revogar bloqueia admissões; cancelar a carteira usa D9. Timestamps medem fila e duração observada, sem garantia de prazo. O prefixo evt- é reservado ao broker.

**Limites:** Não há daemon: poll é chamado pelo hospedeiro. Fonte é rótulo local, não autenticação. Revogação não interrompe chunk admitido. Relógio local pode variar; comparação não é benchmark.

[Word D11 com diagramas](ARQUITETURA-D11.docx) · [Componentes DOT](diagramas/D11-componentes.dot) · [Fluxograma DOT](diagramas/D11-fluxo.dot) · [Perfil](../contratos/PERFIL-D11.md)

## D12 — Serviço local contínuo com parada e retomada

O ÍMPETO agora possui um serviço local opt-in que consulta a regra D11 automaticamente em uma thread dedicada. Os limites da carteira e da ativação continuam válidos, com journal próprio para o ciclo de vida.

A configuração é imutável. O serviço registra proprietário, reserva o poll e chama o broker D11. Encerra ao atingir limites ou estado terminal. Parada persistente é cooperativa; retomada autorizada mantém os polls consumidos.

SQLite separado mantém proprietário, estado, cotas e stop. Recuperação exige confirmação de que o processo anterior parou. Se houver reserva D8 pendente, a retomada bloqueia até reconciliação separada. O serviço não reinicia automaticamente.

**Limites:** Thread do hospedeiro, não serviço instalado do sistema operacional. Fábrica e journals locais confiáveis; prazo de parada depende do chunk/intervalo. Sem boot automático, rede ou autorização ampliada.

[Word D12 com diagramas](ARQUITETURA-D12.docx) · [Componentes DOT](diagramas/D12-componentes.dot) · [Fluxograma DOT](diagramas/D12-fluxo.dot) · [Perfil](../contratos/PERFIL-D12.md)

```mermaid
flowchart TD
 A[Autorização e configuração] --> B[Proprietário durável]
 B --> C{Stop ou limite?}
 C -->|sim| D[Fechar e liberar]
 C -->|não| E{Reserva D8 pendente?}
 E -->|sim| F[Reconciliação separada]
 E -->|não| G[Reservar poll]
 G --> H[Broker D11]
 H --> I[Intervalo]
 I --> C
```

## D13 — Painel local de supervisão e recuperação de processo

O painel D13 expõe estado, orçamento, eventos e controles recentes do serviço D12. Uma revisão por geração impede que um pedido antigo controle uma sessão nova. O comando de parada continua cooperativo.

O painel observa o journal e gera revisão. Controle explícito verifica a geração dentro de uma transação SQLite. Stop marca o próximo ciclo; recover exige confirmação externa de que o processo anterior parou. A reserva D8 é reconciliada à parte.

O journal D12 mantém cotas e proprietário. O painel grava controle aceito, revisão, data e estado em service_panel_audit; a consulta abre SQLite somente leitura. A vista da carteira é observação separada, não snapshot atômico conjunto.

**Limites:** Painel CLI/JSON, não GUI ou serviço do SO. Revisão não é autenticação. Confirmação de parada é externa; journal local confiável. Não mata processos, não instala nem recupera D8 automaticamente.

[Word D13 com diagramas](ARQUITETURA-D13.docx) · [Componentes DOT](diagramas/D13-componentes.dot) · [Fluxograma DOT](diagramas/D13-fluxo.dot) · [Perfil](../contratos/PERFIL-D13.md)

```mermaid
flowchart TD
 A[Status e revisão] --> B{Aprovação e revisão vigente?}
 B -->|não| C[Recusar]
 B -->|sim| D{Ação}
 D -->|stop| E[Marcar flag]
 D -->|recover| F{Parada confirmada?}
 F -->|não| C
 F -->|sim| G[Liberar proprietário]
 E --> H[Auditoria]
 G --> H
 H -.-> I[Retomada e D8 separada]
```

## D14-design.1 — prioridade de revisão documental

Consultar [arquitetura lógica consolidada](ARQUITETURA-LOGICA-D14.md), [telas](TELAS-D14.md) e [Word com desenhos](ARQUITETURA-D14.docx). O plano de desenvolvimento neste ciclo é validar decisões, estados, limites e prova antes de ampliar funcionalidades. D13 continua o runtime candidato; nenhuma interface implementada nesta revisão.

## D15 — coerência de decisão por prova

D13 podia transformar uma falha de observação em busca esgotada, além de descartar uma prova válida cujo valor não satisfez a meta. D15 separa o resultado do adaptador da decisão sobre o objetivo e mantém a evidência negativa válida no journal.

[Word com desenho](ARQUITETURA-D15.docx), [regras lógicas](ARQUITETURA-LOGICA-D15.md), [evidência](VERIFICACAO-D15.md). Maquetes D14 preservadas. Prioridade: validar lógica e continuidade antes de ampliar capacidades.

## D16 — coerência de metas e redução

Recusar contradições de metas antes do registro; reduzir bloqueios transitivos e decidir a busca na fronteira do quantum, prazo e cancelamento sem despachar novas ações.

[Word com desenhos](ARQUITETURA-D16.docx), [arquitetura lógica](ARQUITETURA-LOGICA-D16.md), [evidência](VERIFICACAO-D16.md). Sem ampliar capacidades; maquetes D14 e provas D15 preservadas.

## D17 — continuidade e recuperação

Distinguir indisponibilidade temporária de falha definitiva; conservar tarefa e identidade do despacho, impedir replay quando lookup falha e deferir a missão na carteira sem reembolsar a reserva.

[Word com desenhos](ARQUITETURA-D17.docx), [arquitetura lógica](ARQUITETURA-LOGICA-D17.md), [evidência](VERIFICACAO-D17.md). Maquetes e arquitetura D14–D16 preservadas, sem extensão de capacidades.

## D18 — prova persistida e consistência

Reduzir provas duráveis antes de cancelar busca ociosa e preservar conclusão/exaustão. Ler relatório de missão em snapshot SQLite; ocultar deferimento histórico em missão terminal sem reembolsar orçamento.

[Word com desenhos](ARQUITETURA-D18.docx), [arquitetura lógica](ARQUITETURA-LOGICA-D18.md), [evidência](VERIFICACAO-D18.md). Maquetes e arquitetura D14–D17 preservadas, sem extensão de capacidades.

## D19 — coerência de prova

Aplicar coerência temporal e semântica à entrada IPC e à classificação de resultado; recibos contraditórios não liberam dependentes.

[Word com desenho](ARQUITETURA-D19.docx), [arquitetura lógica](ARQUITETURA-LOGICA-D19.md), [evidência](VERIFICACAO-D19.md). Maquetes e arquitetura D14–D18 preservadas, sem extensão de capacidades.


## D20 — validação integrada e matriz de homologação (29/12/2026)

Validar uma proposta de tarefa contra o objetivo autorizado antes de apresentá-la. O ciclo de execução existente passa pelo mesmo gate de registro, preserva o orçamento e só termina com prova.

397/397 testes locais (384 anteriores + 13 novos); dez dos treze casos falhavam na D19. Três verificações D0 de formato também aprovadas. 182/182 testes (177 anteriores + 5 novos); 4/5 casos novos não passavam na D19.

Ensaio real IPC: nove critérios estáticos, sete capacidades de leitura, uma semente de listagem. Aprovação explícita; pausa com três tarefas concluídas, reabertura de SQLite, retomada até nove; nove traduções, nove recibos e nove registros de journal; nova retomada não repete trabalho; arquivo intacto. Serviço de relógio D12: finished / 1 poll / completed / 1 passo reservado.

Linux/POSIX de laboratório, não instalação homologada. Sonda Windows nativa recusada neste host (exit 2, executed=false, homologated=false); macOS, Windows real, BIM e CAIN reais não homologados. Sandbox permanece API separada, não RPC. Maquetes D14 não são GUI funcional. Sem expansão de efeitos, APIs, capacidades, esquema ou bancos; sem migração nem alteração de histórico terminal. Hash não é assinatura nem prova contra adulteração arbitrária do banco.

Validar estes mesmos gates em cliente e ambiente reais, sem acrescentar funções. Consulte [arquitetura lógica](ARQUITETURA-LOGICA-D20.md), [Word com diagrama](ARQUITETURA-D20.docx) e [verificação](VERIFICACAO-D20.md).


## D21 — perfil Windows candidato (29/12/2026)

Conservar a missão quando o adaptador escolhido não está disponível. A lógica de proatividade não deve trocar de ambiente nem interpretar ausência de resposta como sucesso. Nenhuma alteração no núcleo do ÍMPETO foi necessária.

O candidato exige Windows nativo, configuração local aprovada, raiz absoluta em disco fixo NTFS, identidade de volume/arquivo explícita, missão estática e somente leitura. Seis capacidades existentes (SHA-256, tamanho, ocorrências, linhas, palavras e estatísticas); oito critérios. Não inclui listagem, busca dinâmica, escrita, shell, rede ou aprendizado operacional Windows. O perfil padrão POSIX e seus vínculos históricos permanecem.

183/183 testes (182 anteriores + 1 novos). 412 testes locais: 397 regressões da D20 e 15 novos casos. Três verificações D0 de formato. Os testes do novo perfil usam doubles da API ou a recusa real em Linux; não comprovam a execução Win32.

Ensaio exemplos/windows_d21_lab.py --allow-native: bancada de fixtures temporárias com RPC real, oito critérios previstos, dependência, rejeição de caminho não concedido, hardlink, raiz divergente e replay/lookup. Executado neste host: exit 2, executed=false, homologated=false. Sondas D9/D10 continuam separadas.

Sem homologação nativa, nenhuma alegação de segurança absoluta, proteção contra adulteração arbitrária de SQLite ou prazo rígido durante chamadas síncronas. O banco candidato não aceita o vínculo POSIX. Telas D14 continuam maquetes; BIM/CAIN/Gerente e macOS não homologados. Sem merge, instalação, migração ou novo efeito.

Próximo gate: executar o ensaio em Windows nativo autorizado. Consulte [lógica](ARQUITETURA-LOGICA-D21.md), [Word](ARQUITETURA-D21.docx), [verificação](VERIFICACAO-D21.md).


## D22 — continuidade comprovada em laboratório (29/12/2026)

A missão só avança quando o ÍMPETO possui prova correlacionada. A bancada deixa o coordenador morrer entre o commit do Executor e a confirmação no journal, reabre os bancos e exige confirmação do encerramento e expiração real do lease antes da recuperação.

416/416 testes locais (412 regressões D21 + 4 casos novos do ÍMPETO), três verificações D0 de formato. Ensaio POSIX em processos separados: 8 critérios/6 capacidades, 8 traduções/recibos/journals, 10 ticks. Windows real (CI 52577969251, Python 3.12): aprovado, mesmos 8 critérios, 6 capacidades, 8 traduções, 8 recibos, 8 journals, 10 ticks e zero reexecuções. O laboratório não homologa produção.

Escopo: leitura estática de a.txt em fixture própria, cadeia de oito tarefas, máximo de uma tentativa por tarefa, limite de dez reservas, prazo de missão de 300 s. A raiz Windows exige autorização local e identidade NTFS conforme D21; sem fallback. Nenhuma escrita no alvo, shell, rede operacional, busca dinâmica, nova capacidade, schema ou migração.

Não foi alterado nenhum núcleo de produção, schema, prova comum ou lógica de critérios. A bancada não prova tolerância a falta de energia, corrupção de SQLite ou concorrência externa. O lookup indisponível foi injetado deliberadamente; a morte do processo foi real. BIM/CAIN/Gerente, GUI funcional, macOS e instalação no PC do usuário ainda não homologados.

Próximo gate: Integrar a supervisão de eventos já existente no cenário Windows e verificar pausa, revogação e cancelamento sem duplicação de trabalho. Consulte [lógica](ARQUITETURA-LOGICA-D22.md), [Word](ARQUITETURA-D22.docx), [verificação](VERIFICACAO-D22.md).


## D23 — proatividade supervisionada (29/12/2026)

O ÍMPETO passa a conferir a regra em cada reserva de orçamento, não apenas no início da sessão. Quando uma regra é revogada ou uma carteira chega ao estado terminal, reconcilia evento e ativação ociosos sem emendar novas tarefas, alterar provas ou devolver orçamento.

423/423 testes locais (416 anteriores + 7 novos no ÍMPETO; quatro casos reproduziram falhas na D22), três verificações D0. POSIX: quatro cenários, 17 critérios autorizados, 15 recibos e traduções, 15 reservas, duas tarefas canceladas, zero reexecução. CI Windows 52585636131 aprovada, mesmos quatro cenários. Regressão do ensaio D22 no Windows aprovada: 8 recibos, 10 ticks, recuperação por consulta sem reexecução.

Somente fixtures criadas pela bancada, seis capacidades estáticas já existentes, perfis locais explícitos POSIX e Windows NTFS. Eventos não contêm instruções: a regra fixa carteira, fonte/tipo ou instante, cota, quantum e limite. O rótulo de origem é local confiável, não autenticação de rede. Sem daemon instalado, auto-start, escrita no alvo ou capacidade nova.

Revogar impede reservas seguintes, não interrompe o quantum já admitido nem cancela a missão. Cancelar é comando cooperativo separado. Uma reserva pendente ou proprietário presente impede fechamento automático. Não há homologação de produção, GUI funcional, macOS ou BIM/CAIN/Gerente; testes não equivalem a tolerância a falha elétrica/concorrência arbitrária.

D24: ligar as maquetes D14 ao estado real e controles locais existentes, começando por painel operacional, interpretação e recibos; não criar capacidades adicionais. Consulte [lógica](ARQUITETURA-LOGICA-D23.md), [Word](ARQUITETURA-D23.docx), [verificação](VERIFICACAO-D23.md).


## D24 — 29/12/2026

O painel apresenta a carteira já autorizada pelo host: observa serviço, eventos, reservas e tarefas; permite solicitar pausa cooperativa com revisão de geração. Não inicia nem retoma serviço por conta própria.

198/198 testes locais (4 novos); 435/435 na tríade, 12 novos e três verificações D0. POSIX: modelos reais com 3 critérios, 3 traduções, 3 recibos, 3 reservas, pausa após primeiro recibo, retomada no host, sem reexecução. Windows: nove abas e controles reais exercitados, sem erro de callback; mesmos resultados. Prévia não persistida, lookup não executou, revisão obsoleta recusada, arquivos intactos. Não houve captura de tela nem validação visual no PC do usuário.

Retomar, iniciar, revogar, cancelar e recuperar continuam no host autorizado. Sem auto-start. Relatórios de bancos distintos não são transação distribuída; a pausa usa revisão do serviço, não inferência de estado da carteira.

Sem alteração de schema, nova capacidade RPC, instalação, homologação ou merge. Próximo D25: integração de host em ambiente de teste, reaproveitando autorizações e fábrica de serviço existentes. [Word](ARQUITETURA-D24.docx), [telas](TELAS-D24.md), [lógica](ARQUITETURA-LOGICA-D24.md), [evidência](VERIFICACAO-D24.md).
## D25 — entrega confirmada do Gerente

0.1.0-d25.candidate.1, 29/12/2026. Recebe a ficha real apenas como dados. GerenteHandoff.review liga a ficha e uma missão única já autorizada à regra de sinal, carteira, orçamento e journals duráveis. submit exige revisão exata e aprovação explícita; o broker deduplica e faz valer a quota de um evento. observe devolve o evento correlacionado, orçamento e relatório de missão. Não cria missão, não parte do texto para executar nem inicia o serviço.

POSIX: três critérios, três traduções, três recibos, três reservas; pausa após o primeiro recibo, retomada na mesma ativação, arquivos intactos. Sete testes D25 aprovados. Regressão: 442/442 testes (ÍMPETO 205, EXEGESE 105, Executor 132). Windows D25: aprovado (CI 52609693908, job 162796436798; mesmos três recibos e retomada). Código novo somente no ÍMPETO; EXEGESE e Executor permanecem com os motores D24 testados. Ensaio isolado com a função real montar_pedido e serialização Markdown do BIM fixadas por commit/blob. Modelo, normalização e descoberta de projeto isolados; nenhuma fila real, voz, Ollama, instalação ou homologação. O host confiável tem de associar explicitamente uma missão pré-aprovada ao pedido e confirmar a revisão completa. O identificador da fonte e o digest não autenticam um host remoto.

Próximo: ligação à confirmação real do BIM, sem fila duplicada; CAIN somente após validar o host.
## D26 — confirmação vinculada do Gerente

0.1.0-d26.candidate.1, 29/12/2026. GerenteHost liga uma ficha e uma missão somente leitura já aprovadas ao serviço D12 e à sua fábrica confiável. A revisão vincula a regra, a carteira, os journals, o orçamento, o ID e a configuração do serviço. O Gerente apresenta a revisão e consome uma confirmação específica uma só vez. O broker D25 admite o evento e o serviço D12 inicia a continuidade. O status vem dos journals; uma pausa ou falha não autoriza retomar.

448/448 testes locais (211 ÍMPETO, 105 EXEGESE, 132 Executor; seis novos). POSIX: confirmação real por texto no Gerente BIM candidato, três interpretações, três recibos, três reservas, pausa e retomada explícita sem reexecução, arquivos intactos. Cinco repetições D23 de revogação durante execução aprovadas. Windows D26: aprovado (CI 52623848815); cinco repetições D23 aprovadas. D22/D23/D25 Windows aprovadas nesta execução. A causa da falha D23 anterior não foi isolada.

Configuração local explícita; sessão fixa uma ficha e uma missão aprovada somente leitura. Não há seleção de missão por voz, autenticação do locutor, novo motor, instalação automática ou alteração da fila legada. A revisão completa retorna nos dados da conversa; não houve nova tela, teste de microfone ou ativação no PC do usuário.

Código testado: ÍMPETO `81e457b33e16555cd6af5d4b15b69847784cf64b`; BIM `cd13ac2ff1d264542b6c9f92df2fb2ae3e70a26b`; EXEGESE `5d1489bfecd0cce462cc25662de971194d08bbee`; Executor `2dd3ddf7a239d3dab62a7f2ad6c416fa671e4fbd`. [Candidato BIM](https://github.com/douglascorreacavasso/BIM---o-Jarvis/pull/3); [CI Windows D26](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52623848815).

Próximo: proposta criativa CAIN sem ampliação automática de autorização; validação do bootstrap local BIM.

## D27 — Replanejamento criativo controlado

0.1.0-d27.candidate.1, 29/12/2026. O ÍMPETO mantém autoridade sobre a missão. O CAIN é acionado somente para ordenar as alternativas ainda não investigadas de uma busca por número de linhas; nunca recebe a tarefa para executá-la.

O serviço D12 aceita CAIN somente mediante configuração local aprovada e imutável: porta em loopback, ID de instância, modelo e timeout. O perfil fica incluído na revisão D26. A primeira onda usa a ordenação determinística; depois de uma onda sem alvo, o ÍMPETO pode consultar o CAIN apenas se restarem pelo menos duas alternativas elegíveis. A resposta deve ser uma permutação exata dos índices, sem novos candidatos. O journal já existente registra a decisão e o hash da ordenação; recusa mantém a ordem anterior. Não há alteração de autorização, efeitos ou schemas.

Ensaio integrado Linux e Windows HTTP D27 aprovado: CI 52641888118. No Linux, cinco missões de fixture, 19 traduções, recibos e reservas: proposta válida 3, inválida/instância divergente/ocupado/desligado 4 cada. Pausa e retomada da primeira no mesmo evento, sem reexecução. Windows testou somente o HTTP real, aceitação e recusas, não missão dinâmica. O servidor CAIN v0.6.12 é real; somente o modelo Ollama foi simulado. Memória e arquivos de fixture intactos.

456/456 testes locais aprovados (219 ÍMPETO, 105 EXEGESE, 132 Executor); 14 focais aprovados três vezes após correção.

Contenção observada em status do Gerente após admissão (SQLite bloqueado): somente a observação é repetida por até cerca de 2 s; a conexão da carteira espera até 2 s por bloqueio transitório. BEGIN IMMEDIATE, leases, quotas e reservas não mudaram; nenhum reenvio de sinal. Diagnóstico D23 registra estados e motivos na bancada sem tolerar falhas.

D23 Windows falhou inicialmente em signal_pause_resume (52641887984); diagnóstico acrescentado e nova rodada 52646845207 aprovada. Após correção final, Windows D22 (52646992355), D23 (52646992293) e D26 (52646992302) aprovados, com cinco repetições da revogação. D25 (52646845261) aprovado na rodada intermediária. A causa específica da falha D23 anterior permanece não isolada.

O CAIN recebe nomes relativos elegíveis, hash e critério tipado de linhas; não conteúdo, caminhos absolutos, credenciais ou texto do usuário. O ID de instância é correlação local, não autenticação. Timeout HTTP de inatividade de até 20 s, não garantia de prazo total; prazo e lease da missão são revalidados antes da materialização. A sugestão não demonstra criatividade generalizada. O perfil Windows D21 não oferece listagem dinâmica / dependências; não há fallback automático. O bootstrap no BIM instalado, o Ollama real e a homologação permanecem pendentes.

Código D27 integrado: ÍMPETO `a2a6095c1b2bda136a4e82ecc745ef0219469e14`, EXEGESE `0363a2aa0741ff863a2ef3d8fb3c1b16cb58b0de`, Executor `a3692370192fcf86b0f421dc446fa1cacf390dee`, CAIN `98346ff39b085ac3a330559a832c376478271951`. Correção de contenção/testes: ÍMPETO `d8bdbe09bc0b23b3daebd35f0d58e588f8993804`. [CI D27](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52641888118).

D28: fechar a lacuna de listagem dinâmica e dependências no adaptador Windows nativo, sem relaxar identidade da raiz, vínculos e recibos; depois validar bootstrap do BIM e modelo real.

## D28 — Continuidade dinâmica no Windows

0.1.0-d28.candidate.1, 29/12/2026. Com o catálogo fornecido pelo perfil D28, o ÍMPETO pode expandir a missão de busca a partir da listagem comprovada no Windows. O CAIN permanece opcional, sem direito de executar ou autorizar.

O perfil Windows dinâmico D28 é selecionado explicitamente em configuração local vinculada à missão e à identidade NTFS da raiz, com windows_candidate.profile = "dynamic-d28", approved = true e root_identity = [volume, índice]. O perfil D21 continua estático e não aceita missão dinâmica. Sem fallback automático e sem ampliação de efeitos: somente leitura, um critério de busca, files.list + capacidade correspondente (line_count, text_count ou sha256). O catálogo deriva da configuração local e não de instruções remotas.

CI Executor Windows D28 52648846054: três buscas reais NTFS (linhas, literal, SHA-256), seis recibos com consulta e replay preservados; recusas antes do predecessor e para nomes não listados. Symlink realmente criado e excluído, hardlinks excluídos, excesso de entradas e identidade divergente recusados. D21 estático aprovado, oito recibos, também no CI 52648845944. Arquivos de fixture intactos.

469/469 testes locais aprovados: 219 ÍMPETO, 105 EXEGESE, 145 Executor (13 novos D28).

CI Windows integrado D28 52648998169: cinco missões concluídas, 19 traduções, 19 recibos e 19 reservas. Proposta válida: 3 etapas, demais: 4. Pausa/retomada sem nova ativação; servidor HTTP CAIN real, Ollama simulado.

CI regressão D27 52648997897 aprovado no Linux e no transporte Windows. D21 Windows também aprovado em 52648845944. D28 não altera lógica do ÍMPETO ou EXEGESE; estende a bancada integrada e perfil do Executor.

A listagem não é um snapshot atômico e não fixa a identidade de cada arquivo entre tarefas: os nomes comprovados são reabertos e revalidados na execução. Prazo cooperativo entre chamadas síncronas; não é cancelamento de I/O de kernel. Somente raiz única em disco fixo NTFS, nomes simples ASCII e leitura até 1 MiB, sem recursão, sem escrita, sem shell ou acesso a outro SO. Ollama real, bootstrap BIM instalado, macOS e homologação continuam pendentes.

Executor código candidato `0fbe170d9f2fbb1caa74537f67f2eae8294d8ae4`; ÍMPETO bancada `74e793251ca602edef0d67dc782e6d7572f05ee7`; EXEGESE contrato inalterado `85a42119e7726d812fea6f715109df05084db920`; CAIN inalterado `98346ff39b085ac3a330559a832c376478271951`. [CI Executor D28](https://github.com/douglascorreacavasso/EXECUTOR-UNIVERSAL/actions/runs/52648846054); [CI tríade D28](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52648998169); [CI D27 regressão](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52648997897).

D29: validar provisionamento do host BIM e do CAIN com modelo Ollama real em ambiente local autorizado, mantendo as fronteiras da tríade e os perfis por capacidade. Não instalar nem ativar automaticamente.
