# Evidência D13 — IMPETO

28/12/2026 — candidato Linux/POSIX.

126 testes integrados, seis novos. O subprocesso saiu com código 71 depois da reserva. Painel observou proprietário e reserva, recuperou serviço e D8 separadamente; três polls reservados, dois recibos. Parada e rejeição de controle obsoleto verificadas.

289 testes unitários e integrados aprovados (76 EXEGESE, 87 Executor, 126 ÍMPETO); 20 novos e 269 regressões. Três verificações D0 adicionais de formato. Laboratório Linux/POSIX, sem CI remota.

## Reprodução

Na pasta pai dos três repositórios:

```bash
for d in EXEGESE EXECUTOR-UNIVERSAL IMPETO; do
  (cd "$d" && PYTHONPATH="programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa" python -m unittest discover -s testes -p 'test_*.py' && python testes/test_contratos.py) || exit 1
done
```

Ensaios de interrupção encerram subprocessos reais via os._exit com pontos de falha controlados em diretórios temporários; não equivalem a queda de energia. Testes de comparação unitários usam provas construídas; integração lê arquivos temporários reais. Windows nativo, BIM/CAIN real, serviço instalado e homologação não comprovados.

**Limites locais:** Painel CLI/JSON, não GUI ou serviço do SO. Revisão não é autenticação. Confirmação de parada é externa; journal local confiável. Não mata processos, não instala nem recupera D8 automaticamente.
