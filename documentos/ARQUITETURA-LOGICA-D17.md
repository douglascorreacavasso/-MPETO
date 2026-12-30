# ÍMPETO — continuidade D17

**0.1.0-d17.candidate.1** — suplemento D14–D16.

Quando o trabalhador fica indisponível, a missão não deve confundir a falha de comunicação com a falha do objetivo. D17 conserva o plano e a identidade do despacho para uma retomada explícita.

## Regras

| Regra | Decisão |
|---|---|
| unavailable | Falha de infraestrutura ou processo. Não significa que a política recusou ou que houve ausência de efeito. Envelope sem dados; cliente mapeia para ConnectionError. |
| denied | Recusa explícita da política local, PermissionError sem errno do SO. Não concede nova autoridade nem comprova o que aconteceu em tentativa anterior. |
| invalid / clarify | Comando inválido ou instrução ambígua. Não emitir ação válida por aproximação; D16 mantém diagnóstico e prévia. |
| ok | Dados correlacionados ao envelope; recibo e evidência ainda sujeitos aos validadores D15. Lookup com entry=null é diferente de indisponibilidade. |
| Antes do despacho | Falha temporária do interpretador: pending, tentativas de execução intactas; registrar motivo e não tentar a mesma tarefa novamente nesta chamada. Outras aptas podem seguir. |
| Após despacho | Lookup indisponível: preservar dispatching, comando e tentativas. Não repetir execução nem afirmar ausência de recibo; mesmo no limite de tentativas, aguardar consulta em nova ativação. |
| Retomada | Lookup correlacionado prova resultado ou ausência (None). Apenas ausência confirmada ou perfil sem callback permite replay read-only limitado. Recusa no replay não comprova o efeito anterior; despacho sem comando persistido fica uncertain. |
| Carteira | tick com pausa por serviço: reserva D8 fica deferred, sem reembolso; outras missões seguem. Em carteira sem orçamento, registrar deferimento e avançar cursor. Se quantum acabou, tarefas da missão podem aguardar a próxima chamada. |

## Fluxo

```mermaid
flowchart TB
  a["Selecionar tarefa apta<br/>(respeitar quantum)"]
  b{"Despacho anterior?"}
  c["Traduzir comando"]
  d{"Tradução disponível<br/>e válida?"}
  e{"Lookup: recibo<br/>ou ausência?"}
  f["Anotar pending;<br/>sem tentativa de execução"]
  g["Anotar dispatching;<br/>sem nova execução"]
  h["Validar prova D15<br/>e encerrar tarefa"]
  i["Despachar ou replay<br/>limitado e autorizado"]
  j["Avaliar independentes;<br/>pausar se só resta espera"]
  k["Falha conhecida ou<br/>retorno divergente"]
  a --> b
  b -->|não| c
  b -->|sim, com lookup| e
  b -->|sim, sem lookup| i
  c --> d
  d -->|sim| i
  d -->|temporário| f
  d -->|recusa / inválido| k
  e -->|recibo| h
  e -->|None| i
  e -->|indisponível| g
  e -->|recusa / inválido| k
  h --> j
  f --> j
  g --> j
  k --> j
  i -->|registrar retorno| j
```

## Carteira e reserva D8

```mermaid
flowchart TB
  a["Carteira autorizada<br/>selecionar missão não deferida"]
  b["Reservar quantum D8<br/>sem reembolso"]
  c["Executar loop da missão"]
  d{"Pausada por serviço?"}
  e["Finalizar reserva deferred<br/>registrar motivo"]
  f["Finalizar reserva settled"]
  g{"Ainda há outra missão<br/>viável e saldo?"}
  h["Relatório: pausa ou término<br/>retomada explícita"]
  a --> b
  b --> c
  c --> d
  d -->|sim| e
  d -->|não| f
  e -->|excluir nesta chamada| g
  f --> g
  g -->|sim| a
  g -->|não| h
```

Deferir missão na chamada atual e preservar a reserva; continuar outras missões. Retomada explicitamente autorizada, sem reembolso.

## Telas D14
Central de missão D14: pending ou dispatching com motivo temporário; dependentes não liberadas. Carteira apresenta deferred, não conclusão; contador reservado continua real. Nenhuma tela nova.

## Limites
A repetição autorizada continua limitada pelo prazo e orçamento originais. Indisponibilidade pode ser permanente; não há promessa de recuperar qualquer SO. A carteira conserva pausa da missão até a próxima invocação quando resta motivo temporário no relatório, mesmo se houver outra tarefa pronta fora do quantum. Históricos terminais já gravados não são reabertos. Sem novo estado, API, schema, banco ou daemon.

## Código
core.py: run, _defer, service_deferred; budget.py e portfolio.py; ipc.py: call, translate, diagnose_objective; testes/test_integracao_d17.py

[Word com desenhos](ARQUITETURA-D17.docx) · [Maquetes e arquitetura D14](ARQUITETURA-D14.docx) · [Verificação](VERIFICACAO-D17.md)
