# ÍMPETO — roadmap, laboratório e testes

Estado: roadmap histórico D0; checkpoints D1, D2, D3 e D4 ao final (candidatos testados localmente).

| Rodada | Entrega proposta | Gate |
|---|---|---|
| D0 | Arquitetura, contratos, fixtures e baseline de métricas | schemas e exemplos coerentes |
| R1 | Missões autorizadas, DAG, seleção e logs duráveis | completa lista finita em simulador declarado |
| R2 | Lease, reconciliação, pause, cancelamento e orçamento | crash em cada fronteira sem falso sucesso/duplicação |
| R3 | EXEGESE e Gerente em sandbox; Executor real read-only | recibos externos e ação confirmada sem segundo start |
| R4 | Planejamento MÉTIS/CAIN e busca de alternativa | comparação igual orçamento, alternativas verificadas |
| R5 | Aprendizado de ranking isolado e recuperação | holdout por projeto, drift, baseline, feedback dedup |
| R6 | Studio, instalador, atualização e integração BIM/Nerael | UI real, CI e instalação física conforme PTSA |

## Casos mínimos (metas de aceite, não resultados)

| ID | Ensaio | Esperado |
|---|---|---|
| I-T01 | 10 tarefas com DAG e uma tarefa urgente adicionada após start | uma ativação; ordenação válida; sem duplicatas |
| I-T02 | Uma tarefa falha; duas independentes prontas | independentes avançam; dependente bloqueada |
| I-T03 | Queda imediatamente antes e após despacho/efeito/recibo | reconciliação sem duplicata nem falso sucesso |
| I-T04 | Reinício sem permissão de retomada / com permissão | pause / retoma dentro do escopo |
| I-T05 | Ambiguidade, dependência cíclica, autorização expirada | rejeita/bloqueia com razão e sem efeito |
| I-T06 | Mudança inesperada de capability ou RAM | replaneja ou aguarda, não furar alocação |
| I-T07 | Falha repetitiva e orçamento esgotado | outra opção ou bloqueio; nenhum loop ilimitado |
| I-T08 | Recibo forjado, duplicado ou outro projeto | rejeita; não treina e não conclui |
| I-T09 | Objetivo impossível | closed_incomplete, critério faltante explícito |
| I-T10 | CAIN propõe alternativa inválida ou fora de escopo | rejeita antes de despacho |
| I-T11 | Duas instâncias e lease concorrente | fencing impede efeito duplicado |
| I-T12 | UI pause, cancelamento e retomar | estado corresponde ao backend e sobrevivência ao reinício |
| I-T13 | Políticas/experiência cruzadas | zero vazamento entre receptores/projetos |
| I-T14 | Ordem externa maliciosa em saída de arquivo | trata como dado; não amplia missão |

## Experimento comparativo

30 missões inéditas, estratificadas, com falhas inseridas e dependências; mãos livres após única ativação autorizada. Braços: BIM baseline, BIM+CAIN, BIM+ÍMPETO, BIM+tríade+CAIN. Mesmo orçamento, ambiente, capacidades e critérios; cada missão pareada por semente/alvo. Medir conclusão comprovada, quantidade de intervenções, custo, latência, duplicação, erros recuperáveis e falsos positivos. Não inventar porcentagem; publicar contagens brutas, negativos, intervalos quando aplicável e evidências. Antes de treinar política, congelar holdout. Não promover se não houver benefício ou houver risco/regressão.

## Definição de pronto

Contrato, testes unitários/integração/e2e e negativos aprovados; zero ação fora do escopo/duplicada e zero falsa conclusão; fonte versionada; index, manual, imagens reais, instalador único/rollback e prova física quando aplicável. Branch/PR candidata, revisão e CI. Manter log de decisões e atualizações da documentação a cada rodada.

## Checkpoint D1 — candidato local

R1 parcial (fila finita e estado); R2 parcial (checkpoint/retomada manual); R3 parcial (integração local direta). DAG, lease distribuído, cancelamento, múltiplos nós e BIM ainda pendentes. Evidência: [VERIFICACAO-D1.md](VERIFICACAO-D1.md). Próxima rodada: DAG/lease/reconciliação, gramática tipada mais ampla e adaptador Windows em laboratório autorizado, sem afirmar suporte antes da prova.

## Checkpoint D2 — candidato local

R1: DAG e prioridade implementados no piloto; R2: lease local, reconciliação em duas fronteiras de processo, cancelamento e orçamento parcial; R3: execução read-only integrada. Ainda falta lease distribuído, relógio monotônico persistente, alteração dinâmica de DAG, falhas em todas as fronteiras, replanejamento por CAIN/MÉTIS, e integração BIM/Gerente. [Evidência D2](VERIFICACAO-D2.md). Próximo corte: ampliar descoberta de tarefas e capacidades, ensaios com alternativas autorizadas e interfaces independentes para BIM e CAIN. Preparar e validar adaptador Windows em ambiente físico apropriado antes de afirmar suporte.

## Checkpoint D3 — candidato local

Planejamento dinâmico limitado à busca de um digest em raiz autorizada. Replanejamento aberto, múltiplos critérios dinâmicos, descoberta recursiva e aprendizado continuam pendentes; não há chamada real CAIN. [Evidências](VERIFICACAO-D3.md). Próximo corte: envelopes de proposta e de feedback por receptor, ampliação de metas verificáveis e integração real em laboratório com CAIN/BIM, homologação Windows em ambiente apropriado.

## Checkpoint D4 — candidato local

Aprendizado tabular especializado apenas para busca por digest, sem rede neural, generalização ampla, transporte de rede, CAIN real ou escrita em alvos. O programa mantém o ciclo D3 e roda demo D4 com processos reais. [Evidências](VERIFICACAO-D4.md). Próximo corte: conector real do portfólio com autorização/configuração explícita, ampliar classes de missões e exploração, testar classificação de erros de interpretação e aprendizagem independente. Preparar adaptador Windows em ambiente apropriado e homologar antes de declarar suporte.

## Checkpoint D5

Busca em raiz autorizada, sem recursão; experiência tabular, sem modelo neural ou proposta CAIN real. [Evidências](VERIFICACAO-D5.md). Próxima rodada: preparar conector de propostas real do portfólio, mais metas verificáveis, adaptador Windows em ambiente apropriado. Gate documental: documento de Word com diagramas desenhados e conferidos em cada versão de arquitetura, junto do README e Markdown técnico.

## Checkpoint D6

71 testes integrados, 6 novos. Busca de quatro candidatos com onda 1: 4 recibos (seed + 3), alvo c.txt. Repetição em nova missão com experiência: 2 recibos. Retomada após pausa: 4 recibos únicos. Arquivo binário falha, próximo candidato prossegue. HTTP double CAIN: 2 recibos com proposta válida; duplicação e instância errada rejeitadas.

Próximo: múltiplos objetivos e alternativas autorizadas além de buscas de arquivos; execução real de CAIN com modelo local e interface configurada. [Provas](VERIFICACAO-D6.md). [Arquitetura Word](ARQUITETURA-D6.docx).

## Checkpoint D7

80 testes integrados, 9 novos. Duas missões em projetos distintos: após 2 ticks, um recibo em cada; após retomada, 6 ticks, três recibos por missão. Missão incompleta não impede outra de completar. Serviço ausente adiado uma vez por ativação; outra missão conclui. Proposta de DAG aprovada executa três ações reais; critério divergente recusado sem recibos. Replanejamento de cauda: 3 recibos contra 4 na ordem original, também 3 via carteira; permutação inválida mantém fila.

D8: ampliar tipos de missão e experimentar múltiplas estratégias em holdout; portfólio com limite global explícito e política de prioridades; conexão efetiva BIM/CAIN em ambiente autorizado. [Evidências](VERIFICACAO-D7.md), [Word](ARQUITETURA-D7.docx).

## Checkpoint D8

88 testes integrados, 8 novos. Duas missões de pesos 1 e 3, teto quatro e quantum um: após retomada, 1 e 3 recibos reais; outra ativação não despacha. Quantum 8 limitado a saldo 2. Falha antes da execução deixa reserva pendente, concorrente recusado, recuperação sem reembolso. Serviço indisponível consome a reserva conservadora, outra missão conclui. Prévia automática aprovada executa três tarefas; mínimos de métricas divergentes não concluem. Replanejamento com fornecedor local: três recibos, cauda válida, feedback comprovado.

D9: política de prioridades baseada também em prazos e estimativas verificáveis; supervisor de execução e cancelamento por carteira, avaliação comparativa de proatividade; homologar CAIN/BIM em ambiente autorizado. [Evidências](VERIFICACAO-D8.md), [Word](ARQUITETURA-D8.docx).

## Checkpoint D9

96 testes integrados, 8 novos. Duas missões com prazos 120 e 20 s e estimativa de 5 s/tarefa: a segunda recebe as duas primeiras reservas antes e depois de reabrir o banco. Cancelamento antes da ativação: zero passos; durante serviços: uma reserva, zero recibos; durante despacho: um recibo preservado, demais tarefas canceladas. Reserva interrompida requer recuperação sem reembolso; proprietário expirado exige confirmação explícita, despacho sem confirmação fica uncertain. Worker EXEGESE retorna campo faltante sem recibos; novo objetivo corrigido, gate aprovado, três recibos reais.

D10: avaliação comparativa em holdout entre políticas, previsão de duração baseada em observações verificadas, supervisor de ativação persistente com limites e encerramento controlado; BIM/CAIN real, Windows e CI em laboratório. [Evidências](VERIFICACAO-D9.md), [Word](ARQUITETURA-D9.docx).

## Checkpoint D10

104 testes integrados, oito novos. Uma ativação com limite 2 retomada após reabrir o banco executou exatamente dois ticks; execução direta concorrente recusada. Falha simulada antes do despacho consumiu um tick, recuperação D8 sem reembolso, segundo tick gerou um recibo. Cancelamento fecha ativação sem reabrir. Três recibos reais da mesma capacidade/escopo alimentaram estimativa p75; recaptura não duplicou amostras e outro projeto recebeu fallback. Comparação pareada simples, orçamento 2: política ponderada 1+1 recibos; política por prazo 0+2 e objetivo urgente concluído. Duas novas famílias de critérios recusam falso sucesso. Worker estrito e seleção explícita de seed: três recibos reais.

D11: supervisão local acionada por eventos com política explícita, validação comparativa de maior escala e holdout, medição de tempo fim a fim, integração real BIM/CAIN em laboratório. [Evidências](VERIFICACAO-D10.md), [Word](ARQUITETURA-D10.docx).

## D11 concluída no candidato

113 testes integrados, nove novos. Deduplicação, relógio futuro, cota, origem, retomada, revogação e cancelamento verificados. Ensaio pareado: três ticks e três recibos tanto por evento como manual; uma regra e um sinal para três polls, versus três chamadas autorizadas.

246 testes unitários e de integração aprovados (64 EXEGESE, 69 Executor, 113 ÍMPETO); 24 novos e 222 regressões. Três verificações D0 adicionais de formato (3 schemas, 3 fixtures, 7 negativos, 3 hashes e correlação de IDs por repositório). Laboratório Linux/POSIX; sem CI remota.

### D12 proposta

Serviço local opt-in, ciclo de vida e parada, recorrência limitada e medição longitudinal. Integrar BIM/CAIN reais apenas com autorização e ambiente apropriado.

**Não homologado:** Não há daemon: poll é chamado pelo hospedeiro. Fonte é rótulo local, não autenticação. Revogação não interrompe chunk admitido. Relógio local pode variar; comparação não é benchmark.

## D12 concluída no candidato

120 testes integrados, sete novos. Workers reais concluíram três tarefas em três polls. Parada após um poll e retomada terminaram com três recibos no total. Interrupção preservou reserva e cota. Bancada com relógio: um poll, um passo, carteira concluída.

269 testes unitários e de integração aprovados (70 EXEGESE, 79 Executor, 120 ÍMPETO); 23 novos e 246 regressões. Três verificações D0 adicionais de formato. Laboratório Linux/POSIX, sem CI remota.

### D13 proposta

Host local com configuração, painel de estado, controle de parada e teste de interrupção de processo; integração autorizada BIM/CAIN real.

**Não homologado:** Thread do hospedeiro, não serviço instalado do sistema operacional. Fábrica e journals locais confiáveis; prazo de parada depende do chunk/intervalo. Sem boot automático, rede ou autorização ampliada.

## D13 concluída no candidato

126 testes integrados, seis novos. O subprocesso saiu com código 71 depois da reserva. Painel observou proprietário e reserva, recuperou serviço e D8 separadamente; três polls reservados, dois recibos. Parada e rejeição de controle obsoleto verificadas.

289 testes unitários e integrados aprovados (76 EXEGESE, 87 Executor, 126 ÍMPETO); 20 novos e 269 regressões. Três verificações D0 adicionais de formato. Laboratório Linux/POSIX, sem CI remota.

### D14 proposta

Interface visual do host, gerenciamento de instalação e identidade, ensaios de recuperação de workers e integração BIM/CAIN autorizada.

**Limites:** Painel CLI/JSON, não GUI ou serviço do SO. Revisão não é autenticação. Confirmação de parada é externa; journal local confiável. Não mata processos, não instala nem recupera D8 automaticamente.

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
