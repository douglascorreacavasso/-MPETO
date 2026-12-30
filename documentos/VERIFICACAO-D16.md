# Evidência de regressão D16 — IMPETO

28/12/2026. Candidato 0.1.0-d16.candidate.1, laboratório Linux/POSIX.

**148/148 testes aprovados (134 anteriores + 14 novos).** Tríade: 331/331, sendo 311 regressões D15 e 20 casos novos; três verificações D0 de formato adicionais. Novos casos executados primeiro na baseline D15: 13/14 falharam; todos passaram no D16.

## Casos novos

- `test_conflicting_sizes_refused_before_registration`
- `test_conflicting_hashes_refused`
- `test_utf8_minimum_bytes_conflict`
- `test_compatible_criteria_keep_task_ids_and_different_paths`
- `test_quantum_boundary_reduces_transitive_blocking`
- `test_quantum_boundary_preserves_independent_pending`
- `test_cancel_during_match_keeps_proved_goal`
- `test_cancel_boundary_does_not_leave_static_mission_paused`
- `test_deadline_boundary_closes_remaining_without_dispatch`
- `test_cancel_after_last_observed_nonmatch_keeps_exhaustion`
- `test_invalid_quantum_never_registers`
- `test_late_empty_list_not_proof_of_timely_exhaustion`
- `test_resume_after_interruption_between_receipt_and_discovery`
- `test_cancel_before_new_wave_no_materialization`

## Reprodução (pasta pai dos três repositórios)

```bash
for d in EXEGESE EXECUTOR-UNIVERSAL IMPETO; do
  (cd "$d" && PYTHONPATH="programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa" python -m unittest discover -s testes -p 'test_*.py' && python testes/test_contratos.py) || exit 1
done
```

Comparação da baseline D15: testes e exemplos anteriores, quatro schemas, contratos anteriores, provas D15 e páginas/maquetes D14 preservados byte a byte. Hash do código puro de coerência idêntico nos três receptores e registrado no MANIFEST-D16. Word aberto e renderizado usando LibreOffice, 3 páginas, 2 desenho(s) com fonte DOT/Mermaid. Revisão visual sem cortes.

Bancos e arquivos temporários; relógio, interrupção pós-commit e condições de cancelamento simulados nos casos pertinentes. Demais regressões incluem subprocessos reais controlados. Sem migração histórica, nova interface, adaptador ou integração externa homologada; não equivale a validação no Windows/BIM/CAIN. Não há solver geral nem snapshot físico comum.
