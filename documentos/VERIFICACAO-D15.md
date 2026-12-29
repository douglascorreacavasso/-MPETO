# Evidência de regressão D15 — IMPETO

28/12/2026 — candidato 0.1.0-d15.candidate.1, laboratório Linux/POSIX.

**134/134 testes aprovados (126 anteriores + 8 novos).** Na tríade, 311/311 (83 EXEGESE, 94 Executor, 134 ÍMPETO), incluindo 289 regressões e 22 testes D15. As três verificações D0 de formato também passaram. Ensaios novos executados na baseline antes das correções para demonstrar as lacunas.

## Casos novos

- `test_negative_criterion_retains_proof_and_independent_continues`
- `test_uncertain_receipt_blocks_descendant`
- `test_corrupted_evidence_not_known_failure`
- `test_missing_candidate_blocks_exhaustion`
- `test_all_observed_no_match_exhausts`
- `test_empty_list_is_proven_exhaustion`
- `test_seed_failure_is_blocked`
- `test_hash_valid_impossible_evidence_uncertain`

## Reprodução na pasta pai dos três repositórios

```bash
for d in EXEGESE EXECUTOR-UNIVERSAL IMPETO; do
  (cd "$d" && PYTHONPATH="programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa" python -m unittest discover -s testes -p 'test_*.py' && python testes/test_contratos.py) || exit 1
done
```

Verificados hashes dos quatro schemas e do validador compartilhado conforme MANIFEST-D15. Todos os testes e exemplos anteriores, contratos anteriores e documentos D14 permanecem byte a byte iguais à baseline local. Word D15 aberto e renderizado em três páginas com diagrama incorporado; fontes DOT e Mermaid disponíveis. Maquetes D14 preservadas.

Testes usam arquivos e bancos temporários; provas divergentes e retornos de falha são simulados em casos direcionados. Sem migração de histórico, expansão de capacidades, CI remota comprovada, nova GUI, Windows nativo, integração BIM/CAIN real ou homologação. Hash de recibo não autentica origem.
