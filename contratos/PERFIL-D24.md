# Perfil D24 — consumo local de domínio

Candidato 0.1.0-d24.candidate.1; schema 1.0.0 preservado. O painel apresenta a carteira já autorizada pelo host: observa serviço, eventos, reservas e tarefas; permite solicitar pausa cooperativa com revisão de geração. Não inicia nem retoma serviço por conta própria.

Retomar, iniciar, revogar, cancelar e recuperar continuam no host autorizado. Sem auto-start. Relatórios de bancos distintos não são transação distribuída; a pausa usa revisão do serviço, não inferência de estado da carteira.

Nenhuma ampliação de capability, efeito, autorização, operação RPC, escopo ou formato de resultado. A interface não é autoridade adicional e não autentica rede.
