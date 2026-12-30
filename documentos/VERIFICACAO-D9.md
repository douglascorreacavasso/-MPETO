# Verificação D9 — IMPETO

Data: 28/12/2026; versão 0.1.0-d9.candidate.1. Linux/Python 3.12.16, arquivos temporários e bancos independentes. Não é homologação física.

## Resultado

96 testes integrados, 8 novos. Duas missões com prazos 120 e 20 s e estimativa de 5 s/tarefa: a segunda recebe as duas primeiras reservas antes e depois de reabrir o banco. Cancelamento antes da ativação: zero passos; durante serviços: uma reserva, zero recibos; durante despacho: um recibo preservado, demais tarefas canceladas. Reserva interrompida requer recuperação sem reembolso; proprietário expirado exige confirmação explícita, despacho sem confirmação fica uncertain. Worker EXEGESE retorna campo faltante sem recibos; novo objetivo corrigido, gate aprovado, três recibos reais.

Total conjunto: **201/201** (52 EXEGESE, 53 Executor, 96 integração; 20 novos), três regressões D0 de formato. A execução integrada usa os três candidatos irmãos e workers locais; nenhum CAIN/BIM real. Testes de API Windows usam double, não efeito nativo.

## Reprodução

Na pasta do repositório (os três repos candidatos devem estar lado a lado para integração):

```bash
PYTHONPATH=programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa python -m unittest discover -s testes -p 'test_*.py'
python testes/test_contratos.py
```

## Limitações e promoção

Não há daemon de supervisão, cancelamento instantâneo de I/O, previsão de duração aprendida, adaptador Windows homologado, CAIN/Ollama real, BIM, CI remoto ou instalação física. Sem alteração contratual D0/D4, escrita em alvos ou merge. [Perfil D9](../contratos/PERFIL-D9.md).

Próximo: D10: avaliação comparativa em holdout entre políticas, previsão de duração baseada em observações verificadas, supervisor de ativação persistente com limites e encerramento controlado; BIM/CAIN real, Windows e CI em laboratório.
