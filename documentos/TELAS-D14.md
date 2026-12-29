# ÍMPETO — telas D14
Maquetes estáticas desktop, não interface implementada. Três áreas principais + painel lateral. [Word com documentação integral](ARQUITETURA-D14.docx).
## Navegação e cobertura
| Área | Cobertura |
|---|---|
| Central de missão | Visão geral, fila, supervisão e bloqueios |
| Mesa lógica | Mapa de missões/tarefas, DAG, bloqueios, decisão e histórico |
| Provas e experiência | Provas, auditoria, experiência e estratégia |
| Limites e controle | Configurações, ativação, controle de serviço e recuperação |
## Central de missão
Acompanhar a carteira e iniciar, pausar ou retomar uma missão autorizada.
![Maquete estática 1](diagramas/D14-tela-01.png)
- **Zonas:** Fila de missões; Próxima decisão
- **Ações:** Pausar, Retomar. Proposta, não implementadas.
- **Fonte prevista:** report, portfolio/budget, activation, service_panel
- **Estados e exceções:** Sem missão: orientar seleção; serviço ausente: dados indisponíveis, sem verde falso; pausar não é matar processo.
## Mesa lógica
Inspecionar o encadeamento, o critério, as causas de bloqueio e a próxima tarefa.
![Maquete estática 2](diagramas/D14-tela-02.png)
- **Zonas:** Grafo da missão; Decisão selecionada
- **Ações:** Ver contrato, Ver journal. Proposta, não implementadas.
- **Fonte prevista:** core.report e journal, discovery/pool
- **Estados e exceções:** Seleção mostra arestas e dependências, não permite edição durante despacho; critérios inválidos retornam diagnóstico.
## Provas e experiência
Separar progresso comprovado, resultado do objetivo e informação aprendida.
![Maquete estática 3](diagramas/D14-tela-03.png)
- **Zonas:** Recibos e critérios; Experiência local
- **Ações:** Abrir recibo, Filtrar escopo. Proposta, não implementadas.
- **Fonte prevista:** journal, verified, experience e duration
- **Estados e exceções:** Sem amostras: exibir não disponível; recibo conflitante: incerto, nunca confirmado.
## Limites e controle
Painel lateral da Central; não é uma quarta área de navegação.
![Maquete estática 4](diagramas/D14-tela-04.png)
- **Zonas:** Contexto mantido; Limites e confirmação
- **Ações:** Cancelar, Confirmar recuperação. Proposta, não implementadas.
- **Fonte prevista:** service_panel, supervisor, budget, activation
- **Estados e exceções:** Confirmação mostra revisão e reserva; revisão obsoleta bloqueia ação. Sem confirmação externa, não recuperar.
