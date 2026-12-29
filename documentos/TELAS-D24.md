# ÍMPETO — telas operacionais D24

Suplemento das maquetes D14, usando Tkinter/ttk, cores existentes e três abas. Diagrama de navegação implementada (não captura).

![Mapa das telas](diagramas/D24-telas.png)

| Área | Dados | Ações ligadas |
|---|---|---|
| Central de missão | Fila, estado, polls, orçamento, evento, ativação e reserva | Atualizar; solicitar pausa |
| Mesa lógica | Estado de cada tarefa, tentativas, motivo, supervisão e alocação | Consultar |
| Provas e controles | Recibos registrados e auditoria de controle | Consultar |

## Abrir

Com Python, dependências de testes e Tk instalados, PYTHONPATH apontado para programa, fornecer configuração/journal já preparado pelo host:

```powershell
python -m impeto.desktop --db CAMINHO_SERVICE_DB --id ID_SERVICO
```

Retomar, iniciar, revogar, cancelar e recuperar continuam no host autorizado. Sem auto-start. Relatórios de bancos distintos não são transação distribuída; a pausa usa revisão do serviço, não inferência de estado da carteira.

As áreas D14 que não aparecem como ações ligadas continuam planejamento. A aprovação do candidato não é instalação nem homologação do layout ou acessibilidade.
