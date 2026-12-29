# ÍMPETO — Confirmação e início de missão

29/12/2026. Candidato 0.1.0-d26.candidate.1.

GerenteHost liga uma ficha e uma missão somente leitura já aprovadas ao serviço D12 e à sua fábrica confiável. A revisão vincula a regra, a carteira, os journals, o orçamento, o ID e a configuração do serviço. O Gerente apresenta a revisão e consome uma confirmação específica uma só vez. O broker D25 admite o evento e o serviço D12 inicia a continuidade. O status vem dos journals; uma pausa ou falha não autoriza retomar.

| Fronteira | Regra |
|---|---|
| Provisionar | Host local aprovado cria GerenteHost com missão e ficha fixas. |
| Revisar | Exata revisão de missão, regra e serviço; sem sinal ou despacho. |
| Confirmar | Frase específica; espera mínima 2 s, TTL 180 s, consumo atômico. |
| Iniciar | Um evento; serviço ainda configured; se falhar, informar estado. |
| Observar | Evento, serviço, orçamento, estado da missão; retomada D12/D8 explícita. |

![Fluxo lógico](diagramas/D26-logica.png)

![Integração](diagramas/D26-integracao.png)

448/448 testes locais (211 ÍMPETO, 105 EXEGESE, 132 Executor; seis novos). POSIX: confirmação real por texto no Gerente BIM candidato, três interpretações, três recibos, três reservas, pausa e retomada explícita sem reexecução, arquivos intactos. Cinco repetições D23 de revogação durante execução aprovadas. Windows D26: aprovado (CI 52623848815); cinco repetições D23 aprovadas. D22/D23/D25 Windows aprovadas nesta execução. A causa da falha D23 anterior não foi isolada.

Configuração local explícita; sessão fixa uma ficha e uma missão aprovada somente leitura. Não há seleção de missão por voz, autenticação do locutor, novo motor, instalação automática ou alteração da fila legada. A revisão completa retorna nos dados da conversa; não houve nova tela, teste de microfone ou ativação no PC do usuário.

Código testado: ÍMPETO `81e457b33e16555cd6af5d4b15b69847784cf64b`; BIM `cd13ac2ff1d264542b6c9f92df2fb2ae3e70a26b`; EXEGESE `5d1489bfecd0cce462cc25662de971194d08bbee`; Executor `2dd3ddf7a239d3dab62a7f2ad6c416fa671e4fbd`. [Candidato BIM](https://github.com/douglascorreacavasso/BIM---o-Jarvis/pull/3); [CI Windows D26](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52623848815).
