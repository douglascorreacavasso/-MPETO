# Histórico

## 0.1.0-d23.candidate.1 — 29/12/2026

- O ÍMPETO passa a conferir a regra em cada reserva de orçamento, não apenas no início da sessão. Quando uma regra é revogada ou uma carteira chega ao estado terminal, reconcilia evento e ativação ociosos sem emendar novas tarefas, alterar provas ou devolver orçamento.
- 194/194 (187 anteriores + 7 novos). 423/423 testes locais (416 anteriores + 7 novos no ÍMPETO; quatro casos reproduziram falhas na D22), três verificações D0. POSIX: quatro cenários, 17 critérios autorizados, 15 recibos e traduções, 15 reservas, duas tarefas canceladas, zero reexecução. CI Windows 52585636131 aprovada, mesmos quatro cenários. Regressão do ensaio D22 no Windows aprovada: 8 recibos, 10 ticks, recuperação por consulta sem reexecução.
- Word e fluxograma D23. Núcleos EXEGESE e Executor preservados; três ajustes de supervisão no ÍMPETO.

## 0.1.0-d22.candidate.1 — 29/12/2026

- A missão só avança quando o ÍMPETO possui prova correlacionada. A bancada deixa o coordenador morrer entre o commit do Executor e a confirmação no journal, reabre os bancos e exige confirmação do encerramento e expiração real do lease antes da recuperação.
- 187/187 (183 anteriores + 4 novos). 416/416 testes locais (412 regressões D21 + 4 casos novos do ÍMPETO), três verificações D0 de formato. Ensaio POSIX em processos separados: 8 critérios/6 capacidades, 8 traduções/recibos/journals, 10 ticks. Windows real (CI 52577969251, Python 3.12): aprovado, mesmos 8 critérios, 6 capacidades, 8 traduções, 8 recibos, 8 journals, 10 ticks e zero reexecuções. O laboratório não homologa produção.
- Word e fluxograma D22; nenhuma alteração no núcleo, nenhuma homologação de produção.

## 0.1.0-d21.candidate.1 — 29/12/2026

- Conservar a missão quando o adaptador escolhido não está disponível. A lógica de proatividade não deve trocar de ambiente nem interpretar ausência de resposta como sucesso. Nenhuma alteração no núcleo do ÍMPETO foi necessária.
- 183/183 testes (182 anteriores + 1 novos). 412 testes locais: 397 regressões da D20 e 15 novos casos. Três verificações D0 de formato. Os testes do novo perfil usam doubles da API ou a recusa real em Linux; não comprovam a execução Win32.
- Word e fluxograma D21; perfil Windows não homologado.

## 0.1.0-d20.candidate.1 — 29/12/2026

- Validar uma proposta de tarefa contra o objetivo autorizado antes de apresentá-la. O ciclo de execução existente passa pelo mesmo gate de registro, preserva o orçamento e só termina com prova.
- 182/182 testes (177 anteriores + 5 novos); 4/5 casos novos não passavam na D19. 397/397 testes locais (384 anteriores + 13 novos); dez dos treze casos falhavam na D19. Três verificações D0 de formato também aprovadas. Word D20 com desenho e matriz; sem expansão de escopo.

## 0.1.0-d19.candidate.1 — 29/12/2026

- Aplicar coerência temporal e semântica à entrada IPC e à classificação de resultado; recibos contraditórios não liberam dependentes.
- 15 novos casos na tríade; validador compartilhado atualizado, sem nova capacidade, schema, banco ou tela. Word D19 com desenho e fontes DOT/Mermaid.

## 0.1.0-d18.candidate.1 — 28/12/2026

- Reduzir provas duráveis antes de cancelar busca ociosa e preservar conclusão/exaustão. Ler relatório de missão em snapshot SQLite; ocultar deferimento histórico em missão terminal sem reembolsar orçamento.
- 16 novos casos na tríade; sem nova capacidade, schema, banco ou tela. Word D18 com desenhos e fontes DOT/Mermaid.

## 0.1.0-d17.candidate.1 — 28/12/2026

- Distinguir indisponibilidade temporária de falha definitiva; conservar tarefa e identidade do despacho, impedir replay quando lookup falha e deferir a missão na carteira sem reembolsar a reserva.
- 22 novos casos na tríade; sem nova capacidade, estado, schema, banco ou tela. Word D17 com desenhos e fontes DOT/Mermaid.

## 0.1.0-d16.candidate.1 — 28/12/2026

- Recusar contradições de metas antes do registro; reduzir bloqueios transitivos e decidir a busca na fronteira do quantum, prazo e cancelamento sem despachar novas ações.
- 20 novos casos na tríade; sem nova capacidade, schema, banco ou tela. Word D16 com desenho e fontes DOT/Mermaid.

## 0.1.0-d15.candidate.1 — 28/12/2026

- D13 podia transformar uma falha de observação em busca esgotada, além de descartar uma prova válida cujo valor não satisfez a meta. D15 separa o resultado do adaptador da decisão sobre o objetivo e mantém a evidência negativa válida no journal.
- Coerência de prova e decisão; sem nova capacidade, schema, banco ou tela. 22 casos novos na tríade; documentação Word com desenho e fontes DOT/Mermaid.

## D14-design.1 — 28/12/2026 (somente documentação)

- Arquitetura lógica consolidada: fluxo, estados, decisões, memória e integração; quatro diagramas e quatro maquetes estáticas em Word.
- Revisão da arquitetura-alvo separada do runtime D13; nenhuma alteração no programa, contratos de execução, testes ou VERSION. Regressão D13 repetido: 289/289.

## 0.1.0-d13.candidate.1 — 28/12/2026

- O painel D13 expõe estado, orçamento, eventos e controles recentes do serviço D12. Uma revisão por geração impede que um pedido antigo controle uma sessão nova. O comando de parada continua cooperativo.
- 20 novos testes + 269 regressões: 289/289.
- Word D13, desenhos DOT e Mermaid, perfil e evidências; D12 preservado.

## 0.1.0-d12.candidate.1 — 28/12/2026

- O ÍMPETO agora possui um serviço local opt-in que consulta a regra D11 automaticamente em uma thread dedicada. Os limites da carteira e da ativação continuam válidos, com journal próprio para o ciclo de vida.
- 23 novos testes + 246 regressões: 269/269.
- Word D12, diagramas DOT, perfil e evidências; D11 preservado.

## 0.1.0-d11.candidate.1 — 28/12/2026

- ÍMPETO passa a admitir eventos de uma regra pré-autorizada sem pedir nova aprovação a cada poll. A carteira, os limites e as decisões de execução continuam persistentes e auditáveis.
- 24 novos testes + 222 regressões: 246/246.
- Word D11, diagramas DOT, perfil e evidências; D10 preservado.

## 0.1.0-d10.candidate.1 — 28/12/2026

- Ativação persistente com cota de ticks, retomada explícita e aprendizado descritivo de duração a partir de recibos verificados.
- 21 novos testes + 201 regressões: 222/222.
- Word D10, fontes DOT e perfil D10 versionados; D9 preservado.

## 0.1.0-d9.candidate.1 — 28/12/2026

- Supervisor cooperativo da carteira com cancelamento durável, prazo relativo e folga estimada; recibos e reservas preservados.
- 20 novos testes + 181 regressões: 201/201.
- Word D9, fontes DOT e perfil D9 versionados; D8 preservado.

## 0.1.0-d8.candidate.1 — 28/12/2026

- Política global imutável com reservas anteriores ao despacho, distribuição ponderada por missão e recuperação explícita de reserva pendente; integração opcional do aprendizado/CAIN ao portfólio.
- 20 novos testes + 161 regressões: 181/181.
- Word D8, fontes DOT e perfil D8 versionados; D7 preservado.

## 0.1.0-d7.candidate.1 — 28/12/2026

- Carteira durável de até 16 missões distintas, alternância round-robin, tratamento de serviço temporariamente indisponível, gate de DAG autorizado e reordenação comprovada da cauda de ondas.
- 21 novos testes + 140 regressões: 161/161.
- Word D7 e fontes DOT versionados, D6 preservado.

## 0.1.0-d6.candidate.1 — 28/12/2026

- Replanejamento por ondas de busca verificável; pool/cursor persistidos, observação e avanço após falha ou não correspondência. Conector CAIN opcional, validado e com fallback.
- 17 testes novos + 123 regressões: 140/140.
- Word D6 e fontes DOT publicados no candidato, preservando D5.

## 0.1.0-d5.candidate.1 — 28/12/2026

- Descoberta dinâmica de arquivo por ocorrência literal mínima, expansão de tarefas e experiência D4 reutilizada por objetivo textual separado. Hash anterior preservado; zero ocorrências é observação negativa, não falha de execução.
- 16 novos testes e 107 regressões: 123/123.
- Arquitetura Word com desenhos visuais passa a ser entregável obrigatório por versão.

## 0.1.0-d4.candidate.1 — 28/12/2026

- Cliente de workers locais por JSON stdin/stdout, envelope correlacionado ao hash da missão; porta de proposta externa tipada; banco de experiência separado, feedback comprovado e ranking empírico por observações anteriores.
- 28 novos testes e 79 regressões funcionais aprovados: 107/107.
- Envelope D4 versionado, schemas D0 intactos. Candidato sem homologação externa.

## 0.1.0-d3.candidate.1 — 28/12/2026

- Descoberta de candidato por listagem comprovada, expansão transacional do DAG, busca por SHA-256 esperado, descarte de hipótese incompatível, redução após localizar o alvo e porta local opcional para ordenação de alternativas.
- 27 novos testes e 52 regressões D1/D2 aprovados: 79/79.
- Contrato estrutural D0 preservado, perfil D3 e evidências. Candidato sem homologação externa.

## 0.1.0-d2.candidate.1 — 28/12/2026

- DAG finito validado antes do despacho; opções de prioridade e dependências persistidas, lease SQLite local, journal antes do envio, cancelamento cooperativo e recuperação de recibo ou tentativa limitada.
- 28 novos testes e 24 regressões D1 aprovados, 52/52; regressão contratual D0 preservada.
- Perfil D2 e evidências; candidato sem homologação externa.

## 0.1.0-d1.candidate.1 — 28/12/2026

- Planejador determinístico converte critérios conhecidos em tarefas independentes, persiste fila, dispara em ordem e valida recibo e critério antes da conclusão.
- Perfil D1 e schemas 1.0.0 preservados, 24 testes unitários/integrados aprovados em Linux.
- Candidato não homologado; ver verificação D1.

## 0.1.0-draft.1 — 28/12/2026

- Documentação inicial: arquitetura, fluxogramas, requisitos, dados, roadmap e critérios PTSA.
- Contratos JSON Schema 1.0.0 candidatos compartilhados, exemplos sintéticos e auditoria de formato.
- Nenhum motor operacional, integração, rede neural treinada ou instalador foi homologado nesta revisão.


## 0.1.0-d24.candidate.1 — 29/12/2026

- O painel apresenta a carteira já autorizada pelo host: observa serviço, eventos, reservas e tarefas; permite solicitar pausa cooperativa com revisão de geração. Não inicia nem retoma serviço por conta própria.
- 198/198 testes locais (4 novos); 435/435 na tríade, 12 novos e três verificações D0. POSIX: modelos reais com 3 critérios, 3 traduções, 3 recibos, 3 reservas, pausa após primeiro recibo, retomada no host, sem reexecução. Windows: nove abas e controles reais exercitados, sem erro de callback; mesmos resultados. Prévia não persistida, lookup não executou, revisão obsoleta recusada, arquivos intactos. Não houve captura de tela nem validação visual no PC do usuário.
- Retomar, iniciar, revogar, cancelar e recuperar continuam no host autorizado. Sem auto-start. Relatórios de bancos distintos não são transação distribuída; a pausa usa revisão do serviço, não inferência de estado da carteira.
- Sem nova capacidade, migração, instalação ou merge.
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
