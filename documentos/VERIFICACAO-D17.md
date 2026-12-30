# Evidência de regressão D17 — IMPETO

28/12/2026. Candidato 0.1.0-d17.candidate.1; laboratório Linux/POSIX.

**164/164 testes aprovados (148 anteriores + 16 novos).** Tríade: 353/353 (331 anteriores + 22 novos), além de três verificações D0 de formato. Executados inicialmente na baseline D16: 13/16 dos novos casos falharam neste repositório (17/22 na tríade); todos passaram na D17.

## Casos novos

- `test_translation_outage_preserves_pending_and_independents`
- `test_all_translation_outages_bounded_without_quantum`
- `test_translation_denial_still_terminal`
- `test_lookup_unavailable_no_replay_then_recover`
- `test_unavailable_lookup_at_attempt_limit_stays_recoverable`
- `test_negative_lookup_allows_retry`
- `test_replay_denial_does_not_prove_previous_effect_absent`
- `test_cancel_after_temporary_translation_closes_pending`
- `test_portfolio_defers_mission_and_runs_others_without_refund`
- `test_legacy_portfolio_deferred_finite`
- `test_real_worker_d16_diagnostic_reaches_client`
- `test_client_never_splits_dependency_string`
- `test_worker_launch_resource_error_is_transient`
- `test_real_worker_database_unavailable_then_recovers`
- `test_missing_persisted_command_never_retranslated_on_resume`
- `test_client_rejects_forged_conflicting_indices`


## Reprodução (pasta pai dos três repositórios)

```bash
for d in EXEGESE EXECUTOR-UNIVERSAL IMPETO; do
  (cd "$d" && PYTHONPATH="programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa" python -m unittest discover -s testes -p 'test_*.py' && python testes/test_contratos.py) || exit 1
done
```

Testes, exemplos, contratos e artefatos D14–D16 anteriores preservados byte a byte; quatro schemas e módulos compartilhados proof.py e goal_logic.py conferidos contra MANIFEST-D17. Word aberto e renderizado em LibreOffice: 3 páginas, 2 desenho(s) com fontes DOT/Mermaid. Conferência visual sem cortes.

Os casos incluem falhas injetadas controladas e subprocessos reais, inclusive banco do EXEGESE temporariamente inacessível, restaurado antes de retomada autorizada. A classificação não assegura que a infraestrutura será restaurada; não há repetição ilimitada, reembolso de reserva ou autorização adicional. Não há migração, tela nova, capacidade adicional nem homologação Windows/BIM/CAIN.

