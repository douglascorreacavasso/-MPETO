# Tríade da autonomia — ÍMPETO, EXEGESE e EXECUTOR UNIVERSAL

**Direção e idealização:** Douglas Corrêa Cavasso  
**Revisão:** 0.1.0-draft.1 · 28/12/2026  
**Estado:** documentação de engenharia inicial — proposta, não software implementado, homologado ou instalado.  
**Portfólio:** [DOCUMENTAÇÃO BASE](https://github.com/douglascorreacavasso/DOCUMENTA-O-BASE); [Protocolo Universal](https://github.com/douglascorreacavasso/DOCUMENTA-O-BASE/blob/main/PROTOCOLO.md); [PTSA v1](https://github.com/douglascorreacavasso/DOCUMENTA-O-BASE/blob/main/PTSA_PROTOCOLO_V1.0.md).

## Decisão de arquitetura

Três projetos independentes, integráveis via API local tipada, sem fusão de bancos, grafos, redes neurais, pesos ou históricos. O contrato é público à arquitetura; a experiência permanece particular de cada instância, projeto e receptor. Cada serviço pode ser aberto e testado sozinho, e nenhum depende de uma interface gráfica para executar sua função de domínio.

| Projeto | Pergunta que resolve | Entrada | Saída | Repositório localizado |
|---|---|---|---|---|
| ÍMPETO | O que precisa ser feito agora para atingir a missão? | Objetivos, estado, evidência, capacidade e autorização | Tarefa selecionada, justificativa, estado da missão | -MPETO |
| EXEGESE | O que essa intenção significa, exatamente? | Solicitação, contexto, inventário de capacidades e escopo | Contrato tipado, ambiguidades ou rejeição | EXEGESE |
| Executor Universal | Como realizar a ação, neste ambiente, com evidência? | Contrato validado, autorização e capacidades medidas | Recibo verificável, resultado, erro ou bloqueio | EXECUTOR-UNIVERSAL |

Repositórios individuais criados em 28/12/2026 pelo autor e localizados no GitHub; a publicação dos documentos é verificada por commit. Não inventar números de portfólio: registrar após validar o inventário contemporâneo.

## Fluxo sistêmico

```mermaid
flowchart TD
    U["Douglas / BIM: objetivo autorizado"] --> I["ÍMPETO: missão, prioridade, próximo objetivo"]
    I --> G{"Coordenação de recursos necessária?"}
    G -- Sim --> M["Gerente: reserva e delegação"]
    G -- Não --> X["EXEGESE: interpretação e contrato"]
    M --> X
    X --> V{"Contrato válido, claro e autorizado?"}
    V -- Não --> I
    V -- Sim --> E["Executor: capability, adaptador e ação"]
    E --> P["Validação independente e recibo"]
    P --> I
    I --> D{"Critério de conclusão atingido?"}
    D -- Sim --> F["Missão concluída com evidência"]
    D -- Não --> K{"Há ação viável no escopo?"}
    K -- Sim --> I
    K -- Não --> B["Bloqueio explícito / requisito humano"]
    X -. ambiguidade .-> U
    E -. recurso indisponível .-> M
    I -. estratégia esgotada .-> C["CAIN: proposta criativa isolada"]
    C --> X
```

## Contratos de integração e propriedade

- ÍMPETO é o único proprietário do estado da missão. EXEGESE não decide prioridades globais; Executor não inventa tarefas; o Gerente continua proprietário de reservas e alocação.
- ÍMPETO encaminha a intenção ao EXEGESE diretamente para trabalho simples; para concorrência ou recursos compartilhados usa o Gerente.
- EXEGESE produz uma representação intermediária declarativa, composta de capacidades, parâmetros, precondições, saídas e verificação. Não executa; resolve ambiguidade ou para; nunca converte texto em shell privilegiado por padrão.
- O Executor valida capacidade, escopo, versão, orçamento, autorização vigente, argumentos e ambiente. Faz binding para adaptador, executa no menor privilégio, retorna recibo. Um comando desconhecido é bloqueio, não autorização implícita.
- O CAIN pode sugerir novas combinações via catálogo e evidência; propostas não executam por si. Cada receptor mantém base CAIN separada (R24 como referência de integração candidata, não pressuposto de ganho).
- MÉTIS pode replanejar estados simbólicos; APRENDIZ pode propor receitas, MNEMOS pode fornecer transferência com opt-in, RIP e MOTRIZ fornecem artefatos/contratos e provas. Não confundir capacidade catalogada com capacidade instalada ou homologada.
- BIM: usar o Gerente e a fila existente; seu agente legado é referência de ferramenta, não comprovação de execução universal. V3/CAIN R24 continua consultivo no candidato observado. Não modificar aplicações instaladas nesta rodada.
- NERAEL: interface opcional para oferecer metas e recuperar recibos; não alterar o cérebro, pesos ou grafo canônico sem integração e prova autorizadas.

## Estados e falhas

- Missão: draft → authorized → queued → running → paused/blocked → verified_completed/closed_incomplete/cancelled.
- Tarefa: planned → ready → leased → dispatched → running → verifying → succeeded/failed/blocked/cancelled. Estado uncertain é possível ao cair após efeito e antes do recibo; reconciliar antes de qualquer repetição.
- Resultado de ação `succeeded` descreve apenas a ação com saída verificada; missão só encerra após validar todos os critérios declarados. Um caso bloqueado não é concluído nem treinado como sucesso.
- Idempotência: chave estável por ação e escopo, hash de contrato e recibo, lease com vencimento e fencing token. Repetição após resultado ambíguo exige reconciliação por adaptador, não retry cego.
- Continuidade: checkpoints transacionais, logs encadeados, reinício autorizado por política da missão, orçamento persistente, cancelamento/pause com confirmação de fronteira. Sem execução escondida na máquina ou início automático não autorizado.

## Segurança, governança e dados

Somente alvos explicitamente autorizados. Catálogo allowlist; capacidade declarativa registrada/revisada; sem acesso amplo a credenciais nem exposição de segredos; segredos são referências protegidas pelo adaptador. Conteúdo de arquivo, página ou modelo é dado não confiável. Permissões não aumentam pela interpretação. Fluxo de alto impacto, publicação, alteração de segurança, comunicação externa e mudanças irreversíveis exigem autorização apropriada; se faltar, pausar apenas a dependência e continuar tarefas independentes. Rascunho e simulação não são efeito real.

Isolamento per-receptor/projeto: cada serviço tem sua base imutável versionada e instância local independente; troca apenas contrato, fatos autorizados e recibos. Aprendizado: distinguir regras/receitas, memória episódica, grafo, parâmetros de seleção e treino real de pesos; cada forma tem critérios de prova. Sem promoção automática sem comparação contra baseline, revisão, validação em holdout e rollback. Não compartilhar bases privadas na publicação.

## Ordem de implementação

1. Congelar contratos e fixtures, validar schemas e invariante de estados; cada programa testável com simuladores explícitos.
2. Executor Universal R1: núcleo e adaptadores read-only Windows/Linux; depois sandbox reversível e Mac em hardware/CI apropriados.
3. EXEGESE R1: gramática e transformação tipada, registro de capacidades; baseline determinística; IA local opcional experimental.
4. ÍMPETO R1: fila durável e metas autorizadas, dependências, orçamento, checkpoint e validação; sem descoberta não delimitada.
5. Integração triangular R2 com Gerente/BIM, catálogo MOTRIZ e adaptadores especializados reais isolados.
6. CAIN, MÉTIS e aprendizado condicionado por evidência; teste A/B de benefício; integração de outros receptores em lotes.
7. Instalação, UX, atualização e publicação homologadas por plataforma; preservação de dados, reversão, CI e recibos físicos.

## Critérios transversais de homologação

Proposta de primeira bateria (não executada nesta revisão): 30 missões inéditas estratificadas (dados, arquivos, auditoria, desenvolvimento isolado), baseline no BIM sem a tríade e braços com componentes separados, mesmo orçamento/recursos. Medir conclusão verificada, intervenções humanas, taxas de falhas e falsos sucessos, tentativas duplicadas, uso de CPU/RAM/tempo, segurança de escopo, recuperação e efeitos reais. 100% dos testes de segurança e integridade básicos obrigatórios; zero falso sucesso em negativos; nenhuma ação fora do escopo, nenhum replay indevido. Ganhos de desempenho/aprendizado exigem evidência e comparação justa. Resultados negativos são preservados.

Os marcos são metas, não percentuais de maturação. Seguir PTSA: cada ciclo válido exige hipótese, ação/teste, evidência, estado de entrada/saída e desfecho. Não contar prompts, passos vazios nem log como ciclo.

## Índice do pacote

- [ÍMPETO](https://github.com/douglascorreacavasso/-MPETO)
- [EXEGESE](https://github.com/douglascorreacavasso/EXEGESE)
- [Executor Universal](https://github.com/douglascorreacavasso/EXECUTOR-UNIVERSAL)
- Histórico e decisões: acompanhar CHANGELOG nos três repositórios e a ficha da DOCUMENTAÇÃO BASE.
- O conjunto de schemas e fixtures de contrato é replicado de forma idêntica nas pastas de cada projeto, sob versão e hash de referência; não editar versões divergentes silenciosamente.

## Checkpoint D1

Integração via funções locais e contratos 1.0.0. Três bancos independentes. Critérios listagem/hash, recibo correlacionado à missão e validação de evidência; 15 testes integrados aprovados. Sem CAIN, BIM ou Gerente operacional ainda. [Perfil](../contratos/PERFIL-D1.md) · [prova](VERIFICACAO-D1.md).

## Checkpoint D2

ÍMPETO envia dependências e comprova critérios; EXEGESE aceita catálogo do Executor e usa a interseção com autorização; Executor exige recibos predecessores e fornece lookup. 30 testes integrados, incluindo duas quedas de subprocesso. A autorização não muda e bancos continuam separados. [Perfil D2](../contratos/PERFIL-D2.md) · [verificação](VERIFICACAO-D2.md).

## Checkpoint D3

Busca dinâmica end-to-end com critérios e orçamento, proposta de ordenação sem autoridade, hash verificado e alternativas dispensadas. 46 testes integrados. [Levantamento de programas existentes](PORTFOLIO-D3.md) · [perfil](../contratos/PERFIL-D3.md) · [prova](VERIFICACAO-D3.md).

## Checkpoint D4

Processos locais distintos, envelopes JSON 1.0.0 e hash correlacionado; autorização do Executor local. Experiência de busca opt-in com feedback revalidado em banco separado. 60 testes integrados aprovados. [Perfil](../contratos/PERFIL-D4.md) · [Prova](VERIFICACAO-D4.md). Sem API real CAIN/BIM.

## Checkpoint D5

Busca textual, experiência de metas, correção explícita de aliases e memória operacional separada. Config local opcional learning_db e processos independentes. 65 testes integrados aprovados. [Perfil](../contratos/PERFIL-D5.md) · [Prova](VERIFICACAO-D5.md) · [Word](ARQUITETURA-D5.docx).

## D6 — integração e fronteiras

Replanejamento por ondas de busca verificável; pool/cursor persistidos, observação e avanço após falha ou não correspondência. Conector CAIN opcional, validado e com fallback.

O ÍMPETO mantém o pool/cursor, o EXEGESE interpreta ou retorna prévia explícita, o Executor aplica política independente. CainProvider só ordena nomes do pool na primeira descoberta, quando não houver experiência anterior; opt-in, fallback D4, teste double HTTP local. Nenhuma alteração de missão ou execução por CAIN. Ver [perfil](../contratos/PERFIL-D6.md).

## D7 — integração

Carteira durável de até 16 missões distintas, alternância round-robin, tratamento de serviço temporariamente indisponível, gate de DAG autorizado e reordenação comprovada da cauda de ondas.

Cada missão tem orçamento e configuração próprios. Prévia de DAG não executa; ÍMPETO exige aprovação e compara contra critérios. Replanejamento de onda preserva prefixo materializado; fornecedor CAIN é opcional e não concede autorização. O Executor verifica novamente a política. [Perfil D7](../contratos/PERFIL-D7.md).

## D8 — integração

Política global imutável com reservas anteriores ao despacho, distribuição ponderada por missão e recuperação explícita de reserva pendente; integração opcional do aprendizado/CAIN ao portfólio.

Carteira com teto de passos reservado por missão, sem controle físico de CPU/RAM. Prévia automática de critérios não concede autoridade: gate e verificador permanecem. Executor retorna métricas agregadas sem texto bruto. CAIN opt-in por envelope, sem modelo real. [Perfil D8](../contratos/PERFIL-D8.md).

## D9 — integração

Supervisor cooperativo da carteira com cancelamento durável, prazo relativo e folga estimada; recibos e reservas preservados.

ÍMPETO supervisiona o orçamento e pode cancelar cooperativamente; missão com critério incompleto recebe diagnóstico correlacionado pelo EXEGESE, sem alteração da autorização. Correção demanda novo plano e gate. Executor mantém política e adaptador POSIX; a sonda nativa Windows não participa do RPC e permanece isolada. Sem integração BIM/CAIN real. [Perfil D9](../contratos/PERFIL-D9.md).

## D10 — integração

Ativação persistente com cota de ticks, retomada explícita e aprendizado descritivo de duração a partir de recibos verificados.

A sessão ÍMPETO consome ticks duráveis, revalida recibos de seu journal para estimar duração e mantém o orçamento da carteira. EXEGESE devolve alternativas declaradas, compila critérios estáticos e exige escolha quando há ambiguidade. Executor opt-in verifica grants estáticos e critério independentemente, sem dar autoridade ao pedido. Sonda Windows permanece fora do RPC/catálogo. [Perfil D10](../contratos/PERFIL-D10.md).

## D11 — fronteiras

ÍMPETO passa a admitir eventos de uma regra pré-autorizada sem pedir nova aprovação a cada poll. A carteira, os limites e as decisões de execução continuam persistentes e auditáveis.

A regra fixa carteira, origem e cotas. Sinal duplicado não cria sessão; relógio libera uma vez. Claim persistente antecede a ativação D10; cada poll processa um chunk e a retomada mantém os limites D8.

Gerente/BIM autoriza missão e regra; ÍMPETO mantém sessão, EXEGESE interpreta ou resolve referência, Executor executa capacidades concedidas. A escrita D11 é laboratório isolado e não constitui rota RPC; CAIN não eleva autorização. [Perfil comum](../contratos/PERFIL-D11.md).

## D12 — fronteiras

O ÍMPETO agora possui um serviço local opt-in que consulta a regra D11 automaticamente em uma thread dedicada. Os limites da carteira e da ativação continuam válidos, com journal próprio para o ciclo de vida.

A configuração é imutável. O serviço registra proprietário, reserva o poll e chama o broker D11. Encerra ao atingir limites ou estado terminal. Parada persistente é cooperativa; retomada autorizada mantém os polls consumidos.

Gerente/BIM autoriza missão e regra; ÍMPETO mantém sessão, EXEGESE interpreta ou resolve referência, Executor executa capacidades concedidas. A escrita/reconciliação D12 é laboratório isolado e não constitui rota RPC; CAIN não eleva autorização. [Perfil comum](../contratos/PERFIL-D12.md).

## D13 — fronteiras

O painel D13 expõe estado, orçamento, eventos e controles recentes do serviço D12. Uma revisão por geração impede que um pedido antigo controle uma sessão nova. O comando de parada continua cooperativo.

O painel observa o journal e gera revisão. Controle explícito verifica a geração dentro de uma transação SQLite. Stop marca o próximo ciclo; recover exige confirmação externa de que o processo anterior parou. A reserva D8 é reconciliada à parte.

Gerente/BIM autoriza; ÍMPETO supervisiona; EXEGESE compara provas; Executor usa leitura existente e laboratório isolado. O novo rollback em grupo não integra RPC. O CAIN continua consultivo, sem ampliar autorização. [Perfil D13](../contratos/PERFIL-D13.md).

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
