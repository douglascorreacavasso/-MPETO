# ÍMPETO — arquitetura lógica D14

**D14-design.1, 28/12/2026** — projeto documental. Runtime preservado: `0.1.0-d13.candidate.1`.

[Documento Word com diagramas e telas](ARQUITETURA-D14.docx) | [Telas](TELAS-D14.md)

## Papel e limites
ÍMPETO responde à pergunta: o que ainda falta para cumprir um objetivo autorizado? Ele organiza o trabalho necessário, escolhe uma próxima tarefa viável, acompanha a evidência e retoma após interrupções. O Gerente coordena programas; ÍMPETO sustenta a missão. O CAIN sugere alternativas; EXEGESE traduz; Executor realiza.
| Elemento | Regra de funcionamento |
|---|---|
| Entrada | Missão com objetivo, critérios, autorização e limites; regras de ativação, carteira e relatórios; catálogo efetivamente disponível. |
| Saída | Plano de tarefas, solicitação de tradução, despacho validado, decisões registradas, relatório de progresso, pedido de esclarecimento ou bloqueio. |
| Estado D13 | Planejamento determinístico de critérios tipados e busca limitada; DAG, carteira, checkpoint, reservas, eventos e painel CLI/JSON. |
| Arquitetura-alvo (proposta) | Converter objetivo em lacunas observáveis e plano causal verificável. Não é um agente que executa qualquer comando por conta própria. |
A lógica é a especialidade; o programa não substitui a autoridade, não inventa objetivos e não manipula o SO diretamente.
```mermaid
flowchart TB
  a["Fonte de objetivo<br/>BIM / Gerente / pessoa"]
  b["Ativação + carteira<br/>seleção de missão"]
  c["Núcleo lógico<br/>critérios → DAG → decisão"]
  d["EXEGESE + Executor<br/>tradução e recibo"]
  e["Journal + experiência<br/>checkpoint, validação, revisão"]
  a --> b
  b --> c
  c -->|tarefa| d
  d -->|recibo| c
  c -->|registrar| e
  e -->|recuperar| c
```
[Fonte DOT](diagramas/D14-logica-01.dot)
## Integração lógica da tríade
O ciclo de responsabilidade é fechado por evidência, não por uma mensagem informal de que a tarefa terminou.
| Elemento | Regra de funcionamento |
|---|---|
| Objetivo e missão | BIM, pessoa ou Gerente origina a necessidade; ÍMPETO registra critérios, escopo, orçamento, autorização e dependências. Não confundir objetivo com comando. |
| Tarefa e contrato | ÍMPETO solicita tradução; EXEGESE entrega comando tipado ou diagnóstico. ÍMPETO confere correspondência com seu plano; só então envia ao Executor. |
| Efeito e evidência | Executor verifica autoridade local, executa e retorna recibo associado ao comando; ÍMPETO compara o recibo e a evidência com o critério final. |
| CAIN e modelos locais | Alternativas ou candidatos são sugestões. Sem ampliar lista, escopo, efeito, permissões ou orçamento. Não existe dependência obrigatória de modelo local neste candidato. |
| Persistência | Memórias e bancos separados por função e escopo. Identificadores e hashes correlacionam missão, tarefa, comando e recibo; reinício reconstitui a partir do journal, não do discurso. |
D13: integração por processos locais e envelopes JSON; laboratório Linux/POSIX. BIM, Gerente e CAIN real não homologados. O desenho conceitual não representa conexões externas ativas.
A seta EXEGESE → Executor representa a passagem lógica do comando validado por ÍMPETO, não uma conexão de execução direta entre os dois workers.
```mermaid
flowchart TB
  a["BIM / pessoa / Gerente<br/>Objetivo + autorização"]
  b["ÍMPETO<br/>Missão, DAG, próxima ação"]
  c["EXEGESE<br/>Comando tipado ou dúvida"]
  d["Executor Universal<br/>Política, adaptador, execução"]
  e["Recibo + evidência<br/>correlacionados"]
  f["ÍMPETO<br/>Critério, progresso, próxima ação"]
  g["CAIN<br/>Alternativas — sem autoridade"]
  a -->|objetivo| b
  b -->|tarefa| c
  c -->|contrato via ÍMPETO| d
  c -->|dúvida| b
  d -->|prova| e
  e -->|verificar| f
  f -->|continuar se necessário| b
  g -->|sugestão| b
```
[Fonte DOT](diagramas/D14-logica-02.dot)
## Algoritmo de decisão e execução
A decisão atual (D13) começa pela missão persistida e termina por uma nova observação ou estado terminal. Uma tarefa pronta exige todos os predecessores bem-sucedidos.
| Elemento | Regra de funcionamento |
|---|---|
| 1. Preparar | Validar missão e critérios; plan/register registra plano canônico e verifica DAG sem ciclos. register_proposal aceita apenas proposta explicitamente aprovada e correspondente aos critérios. |
| 2. Selecionar | Reconciliar despacho pendente primeiro. Entre aptas, prioridade decrescente e ID lexical; dependências terminais sem sucesso bloqueiam a descendente, não as independentes. |
| 3. Despachar | Traduzir pelo EXEGESE, conferir comando contra tarefa, persistir tentativa e dispatching antes de executar; manter lease/fence e prazo. |
| 4. Verificar | Conferir identidade, hash, efeito, recibo e prova do critério. lookup antes de eventual repetição read-only com mesma identidade; resultado incerto não é sucesso. |
| 5. Continuar | Atualizar journal e estado; expandir busca quando aplicável; seguir outra tarefa pronta até critério, limite, pausa ou ausência de caminho. |
Rastreio: programa/impeto/core.py (plan, register, run, report, verified); supervisor.py.
```mermaid
flowchart TB
  a["Missão + checkpoint"]
  b["Existe despacho pendente?"]
  c["lookup / reconciliar"]
  d["Próxima tarefa apta?"]
  e["Traduzir e persistir despacho"]
  f["Executor → recibo"]
  g["Critério verificado?"]
  h["Registrar sucesso ou falha<br/>reavaliar DAG"]
  i["Pausar / encerrar<br/>com motivo explícito"]
  a --> b
  b -->|sim| c
  b -->|não| d
  c --> g
  d -->|sim| e
  d -->|não / limite| i
  e --> f
  f --> g
  g -->|sim ou não| h
  h -->|continuar| b
```
[Fonte DOT](diagramas/D14-logica-03.dot)
## Máquina de estados e encerramento
O núcleo decide o que é trabalho efetivamente realizado. O relatório da missão não deve confundir uma operação de leitura bem-sucedida com a realização do objetivo de busca.
| Elemento | Regra de funcionamento |
|---|---|
| pending → dispatching | Tarefa apta + autorização + limite; tentativa durável antes de chamada externa. |
| dispatching → succeeded | Recibo corresponde ao comando; prova satisfaz a operação e o critério de tarefa. |
| failed / blocked / uncertain | Falha conhecida, pré-requisito/autoridade insuficiente, ou efeito/recibo não resolvido. Dependentes ficam bloqueadas; independentes podem seguir. |
| cancelled / skipped | Cancelamento cooperativo ou candidatos dispensados após encontrar objetivo; não contam como sucesso artificial. |
| Relatório estático | completed somente se todas as tarefas sucederem; cancelled ou closed_incomplete para terminalidade sem sucesso integral; paused enquanto trabalho não terminal. |
| Relatório dinâmico | Encontrado com correspondência comprovada, esgotado sem correspondência ou bloqueado. Leitura válida sem match altera evidência, não fecha como sucesso. |
Rastreio: core.py (TERMINAL, report, run), discovery.py e supervisor.py.
```mermaid
flowchart TB
  a["pending"]
  b["dispatching"]
  c["succeeded"]
  d["failed / blocked"]
  e["uncertain"]
  f["cancelled / skipped"]
  g["Relatório da missão<br/>completed / paused / closed_incomplete / cancelled"]
  a -->|apta| b
  b -->|prova| c
  b -->|falha| d
  b -->|incerteza| e
  a -->|stop / match| f
  a -->|dep. falhou| d
  c --> g
  d --> g
  e --> g
  f --> g
```
[Fonte DOT](diagramas/D14-logica-04.dot)
## Planejamento, experiência e limites
Na busca dinâmica D13, o conjunto observável vem de listagem verificada: raiz autorizada, até 50 entradas e 1–49 candidatos conforme orçamento. CAIN nunca cria candidatos fora da lista.
| Elemento | Regra de funcionamento |
|---|---|
| Descoberta | Um critério files.locate_sha256, files.locate_text ou files.locate_lines; lista inicial, filtro de nomes simples, ordenação lexical ou permutação exata válida. Ondas de linhas admitem reordenação somente da cauda. |
| Aprendizado local | ExperienceBook registra acertos e não acertos comprovados, por escopo e candidato; probabilidade suavizada (acertos+1)/(observações+2). CAIN pode sugerir ordenação; fallback determinístico. |
| Carteira | Reserva persistente antes da chamada; uma pendência por carteira, sem reembolso. Escolha pelo menor (passos reservados+1)/peso, desempate round-robin; quando há prazo, menor folga estimada vem primeiro. |
| Tempo e ativação | Estimativa p75 das últimas 64 amostras por capacidade/escopo, mínimo 3; fallback se insuficiente. Regras de evento e ativação limitadas e deduplicadas. Serviço local em thread, não daemon instalado. |
| Lógica-alvo proposta | Representar estado observado S, objetivo G como predicados; lacuna = predicados de G ainda não provados. Uma ação candidata tem pré-condição P e pós-condição Q; admitir só se P provada, Q reduz lacuna, catálogo/escopo/orçamento válidos. |
Planejamento-alvo: se lacuna vazia, concluir; se não há ação viável, buscar observação autorizada, solicitar dado faltante, sugerir alternativa ao CAIN ou declarar bloqueio. Não adicionar módulos nesta rodada; formalizar e testar essa lógica antes de ampliá-la.
Rastreio: discovery.py, experience.py, cain.py, budget.py, duration.py, activation.py, events.py, local_service.py, service_panel.py.
## Exemplo de raciocínio ponta a ponta
Cenário fictício: BIM pede localizar um arquivo com pelo menos 10 linhas dentro de uma pasta de laboratório em modo somente leitura. Critério: files.locate_lines, máximo 3 candidatos, ondas de 1, lista inicial e orçamento para 4 tarefas. Os dados abaixo ilustram o protocolo, não constituem teste.
| Elemento | Regra de funcionamento |
|---|---|
| S0 · lacuna | Não se sabe qual arquivo satisfaz o critério. ÍMPETO deriva listagem da raiz e não inventa nomes. |
| T1 · observar | EXEGESE traduz 'listar arquivos'; Executor devolve nomes a.txt, b.txt, c.txt com evidência. ÍMPETO aceita o conjunto e fixa o pool. |
| T2 · medir | 'contar linhas de a.txt' retorna 4. Operação verificada, mas objetivo não satisfeito. Registrar miss; planejar próxima onda. |
| T3 · medir | 'contar linhas de b.txt' retorna 12. Recibo verificado + 12 ≥ 10 satisfaz a meta; c.txt pendente é dispensado. |
| Sfinal · encerrar | Resultado indica b.txt e recibo da medição; 3 leituras verificadas, 1 tarefa dispensada. Se todos falhassem no critério, esgotado; se prova faltasse, bloqueado/incerto. |
Se o programa reiniciar após T3 ser despachada, primeiro consulta receipt/lookup e reconcilia; não presume resultado nem refaz efeito desconhecido. A arquitetura-alvo generaliza o mesmo encadeamento de observação, lacuna, plano, prova e fechamento.
## Critérios de aceite (proposta, não resultados)
| Critério | Condição |
|---|---|
| A1 — responsabilidade | Para cada decisão, identificar se é ÍMPETO, EXEGESE ou Executor. Nenhum componente pode ampliar autorização por interpretação. |
| A2 — prova | Cada critério precisa de evidência correlacionada; falha, incerteza, esgotamento e conclusão permanecem distintos. |
| A3 — continuidade | Reiniciar em fronteira de despacho, consultar estado durável e não repetir efeitos desconhecidos; efeito, escopo e limites permanecem. |
| A4 — interface | Cada controle deve refletir estado real e revisão; sem backend, mostrar indisponível. Toda tela representa dados da fonte indicada, não estimativa verde. |
| A5 — arquitetura antes de expansão | Priorizar as lacunas lógicas registradas nesta especificação, validar casos de decisão e refinamento do contrato existente antes de adicionar capacidades. |
