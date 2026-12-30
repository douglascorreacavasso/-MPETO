# Verificação D6 — ÍMPETO

Data: 28/12/2026. Linux x86_64, Python 3.12.16, arquivos temporários. Candidato.

## Resultados

| Suíte | Anterior | Novos | Aprovados |
|---|---:|---:|---:|
| EXEGESE | 28 | 6 | 34 |
| Executor | 30 | 5 | 35 |
| Integração ÍMPETO | 65 | 6 | 71 |
| Total | 123 | 17 | 140 |

71 testes integrados, 6 novos. Busca de quatro candidatos com onda 1: 4 recibos (seed + 3), alvo c.txt. Repetição em nova missão com experiência: 2 recibos. Retomada após pausa: 4 recibos únicos. Arquivo binário falha, próximo candidato prossegue. HTTP double CAIN: 2 recibos com proposta válida; duplicação e instância errada rejeitadas.

Três regressões D0: cada uma 3 schemas + 3 fixtures + 7 negativos + 3 hashes e correlação de IDs. Não contam nos 140. Schemas e envelope D4 não alterados.

## Reprodução

No diretório pai dos três programas (clones/scratch no mesmo nível, com diretórios IMPETO, EXEGESE, EXECUTOR-UNIVERSAL):

```bash
export PYTHONPATH="$PWD/IMPETO/programa:$PWD/EXEGESE/programa:$PWD/EXECUTOR-UNIVERSAL/programa"
for d in EXEGESE EXECUTOR-UNIVERSAL IMPETO; do
  python -m unittest discover -s "$d/testes" -q || exit
  python "$d/testes/test_contratos.py" || exit
done
```

O teste HTTP do CAIN é um double do contrato atual, não uma execução do modelo CAIN/Ollama. Windows, BIM, instalação em hardware físico, CI remoto e homologação de produção não executados. Nenhum benchmark geral; a redução de recibos é da fixture pareada.
