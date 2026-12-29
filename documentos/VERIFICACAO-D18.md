# Evidência de regressão D18 — IMPETO

28/12/2026. Candidato 0.1.0-d18.candidate.1; laboratório Linux/POSIX.

**172/172 testes aprovados (164 anteriores + 8 novos).** Tríade: 369/369 (353 anteriores + 16 novos), além de três verificações D0 de formato. Executados inicialmente na baseline D17: 6/8 novos casos falharam neste repositório (11/16 na tríade); todos passaram na D18.

## Casos novos

- `test_cancel_after_match_commit_preserves_completed`
- `test_cancel_after_last_nonmatch_preserves_exhaustion`
- `test_cancel_after_empty_seed_preserves_exhaustion`
- `test_cancel_between_waves_does_not_expand`
- `test_cancel_after_seed_commit_does_not_materialize`
- `test_report_snapshot_on_concurrent_discovery_commit`
- `test_abrupt_process_exit_after_proof_then_confirmed_cancel`
- `test_terminal_report_hides_stale_deferred_after_external_completion`


## Reprodução (pasta pai dos três repositórios)

```bash
for d in EXEGESE EXECUTOR-UNIVERSAL IMPETO; do
  (cd "$d" && PYTHONPATH="programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa" python -m unittest discover -s testes -p 'test_*.py' && python testes/test_contratos.py) || exit 1
done
```

Testes, exemplos, contratos e artefatos D14–D17 anteriores preservados byte a byte; quatro schemas e módulos compartilhados proof.py e goal_logic.py conferidos contra MANIFEST-D18. Word aberto e renderizado em LibreOffice: 3 páginas, 2 desenho(s) com fontes DOT/Mermaid. Conferência visual sem cortes.

Ensaio de interrupção do processo real após commit da prova (relógio simulado para expiração de lease), leitura concorrente de duas conexões WAL, falhas/interferências injetadas controladas (trigger de ensino e recibos duplicados de bancos isolados). Sem inferir processo parado pela lease, sem snapshot global entre bancos, sem migração, reparo de registros históricos, nova tela, capacidade ou homologação Windows/BIM/CAIN.
