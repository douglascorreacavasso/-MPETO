# ÍMPETO — Supervisão desktop de missões

29/12/2026. Candidato 0.1.0-d24.candidate.1.

O painel apresenta a carteira já autorizada pelo host: observa serviço, eventos, reservas e tarefas; permite solicitar pausa cooperativa com revisão de geração. Não inicia nem retoma serviço por conta própria.

| Regra | Decisão |
|---|---|
| Contexto | ServicePanel resolve serviço configurado; confirma vínculo e digest da regra. |
| Observação | SQLite mode=ro por banco, usando os relatórios de domínio existentes. |
| Controle | Confirmação humana e CAS de revisão; pausa não mata o processo. |
| Falha | Limpar estado visível e bloquear controle até obter nova leitura. |

![Fluxo D24](diagramas/D24-logica.png)

O módulo desktop.py separa o modelo consumido pela interface de Tk/ttk. desktop_ui.py usa fila e thread de trabalho para manter a janela responsiva; nenhuma regra de domínio reside no widget. A janela não inicia execução ao fechar; falhas limpam dados/controles correspondentes.

Retomar, iniciar, revogar, cancelar e recuperar continuam no host autorizado. Sem auto-start. Relatórios de bancos distintos não são transação distribuída; a pausa usa revisão do serviço, não inferência de estado da carteira.

Código testado: ÍMPETO `5678a8bb0504fdda1692e02977bdb0f49094c900`, EXEGESE `d856f22925ef8181c1c34f1fe995cf0f5c41fbc6`, Executor `48029f07d9440ed2e5b003162fe70581291bb62a`. [CI Windows D24](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52596980031), job 162752759977. [Regressão D23 Windows](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52596979792) aprovada; oito recibos no cenário de pausa/retomada e 15 no conjunto de quatro cenários. [Regressão D22](https://github.com/douglascorreacavasso/-MPETO/actions/runs/52596979886) aprovada: 8 recibos, 10 ticks, recuperação por lookup.
