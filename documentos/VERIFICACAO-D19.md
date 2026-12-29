# Evidência de regressão D19 — IMPETO

29/12/2026. Candidato 0.1.0-d19.candidate.1; laboratório Linux/POSIX.

**177/177 testes aprovados (172 anteriores + 5 novos).** Tríade: 384/384 (369 anteriores + 15 novos), além de três verificações D0 de formato. Executados primeiro na baseline D18: 3/5 novos casos falharam neste repositório (12/15 na tríade); todos passaram na D19.

## Casos novos

- `test_reversed_receipt_is_uncertain_and_blocks_child`
- `test_nonproof_with_success_hash_is_not_known_failure`
- `test_offset_chronology_uses_instants_not_text`
- `test_submicrosecond_reversal_is_uncertain`
- `test_failed_with_empty_proof_still_known_failure`


## Reprodução (pasta pai dos três repositórios)

```bash
for d in EXEGESE EXECUTOR-UNIVERSAL IMPETO; do
  (cd "$d" && PYTHONPATH="programa:../EXEGESE/programa:../EXECUTOR-UNIVERSAL/programa" python -m unittest discover -s testes -p 'test_*.py' && python testes/test_contratos.py) || exit 1
done
```

Testes, exemplos, contratos e artefatos D14–D18 anteriores preservados byte a byte; quatro schemas e goal_logic.py intactos, proof.py atualizado e idêntico nos três programas conforme MANIFEST-D19. Word renderizado em LibreOffice: duas páginas com um fluxograma incorporado, fonte DOT/Mermaid; revisão visual sem cortes.

Testes com observações reais locais, recibos sintéticos/modificados, clock civil simulado, cronologia com fuso e fração submicrossegundo, falha coerente e retorno indeterminado. Regressão inclui ensaio real de subprocessos e demais casos D0–D18. Sem migração de registros/estado terminal, garantia de sincronização do relógio, correção automática de histórico, tela ou capacidade nova; sem homologação Windows/BIM/CAIN.
