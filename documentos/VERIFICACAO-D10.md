# Verificação D10 — IMPETO

28/12/2026; versão 0.1.0-d10.candidate.1. Linux/Python 3.12.16, arquivos temporários e bancos independentes. Não é homologação física.

## Resultados

104 testes integrados, oito novos. Uma ativação com limite 2 retomada após reabrir o banco executou exatamente dois ticks; execução direta concorrente recusada. Falha simulada antes do despacho consumiu um tick, recuperação D8 sem reembolso, segundo tick gerou um recibo. Cancelamento fecha ativação sem reabrir. Três recibos reais da mesma capacidade/escopo alimentaram estimativa p75; recaptura não duplicou amostras e outro projeto recebeu fallback. Comparação pareada simples, orçamento 2: política ponderada 1+1 recibos; política por prazo 0+2 e objetivo urgente concluído. Duas novas famílias de critérios recusam falso sucesso. Worker estrito e seleção explícita de seed: três recibos reais.

Total conjunto: **222/222** testes (58 EXEGESE, 60 Executor, 104 integração; 21 novos), três regressões D0 de formato. Workers locais reais; sonda Windows usa double, não efeito nativo.

## Reprodução

Na pasta do repositório (três candidatos irmãos para integração):

```bash
PYTHONPATH=programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa python -m unittest discover -s testes -p 'test_*.py'
python testes/test_contratos.py
```

## Limites

Estimativa de duração de recibo, não latência fim a fim. Comparação simples, não benchmark geral. Sem daemon, cancelamento instantâneo, modelo neural, adaptador Windows homologado, CAIN/Ollama real, BIM, CI remota, instalação física, escrita nos alvos ou merge. [Perfil D10](../contratos/PERFIL-D10.md).

Próximo: D11: supervisão local acionada por eventos com política explícita, validação comparativa de maior escala e holdout, medição de tempo fim a fim, integração real BIM/CAIN em laboratório.
