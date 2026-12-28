# ÍMPETO — Motor de Proatividade Autônoma

**Versão candidata:** 0.1.0-d1.candidate.1 · 28/12/2026  
**Direção:** Douglas Corrêa Cavasso  
**Estado:** primeiro piloto funcional local em candidato, somente leitura, não homologado.

ÍMPETO mantém uma missão autorizada ativa, identifica lacunas e tarefas necessárias, escolhe o próximo passo viável e acompanha a conclusão com evidência, utilizando outros programas em vez de refazer suas especialidades. Não é o Gerente, o EXEGESE, o Executor ou o CAIN.

- [Especificação e arquitetura](documentos/ARQUITETURA.md)
- [Plano de desenvolvimento e testes](documentos/PLANO-DE-DESENVOLVIMENTO.md)
- [Integração entre os três programas](documentos/INTEGRACAO-TRIADE.md)
- [Perfil de execução D1](contratos/PERFIL-D1.md)
- [Evidência de testes D1](documentos/VERIFICACAO-D1.md)
- [Verificação D0](documentos/VERIFICACAO-D0.md)
- [Contrato compartilhado](contratos/CONTRATO.md)
- [Exemplo de missão](exemplos/mission.json)

## Estado e publicação
Repositório: `-MPETO`. Projeto novo deve ser inicialmente desenvolvido em candidato isolado. Fonte, página INDEX, instalador único, capturas reais e recibos só serão entregues quando existirem e forem comprovados. D1 é código candidato, não release.

## Piloto D1

Planejador determinístico converte critérios conhecidos em tarefas independentes, persiste fila, dispara em ordem e valida recibo e critério antes da conclusão. Veja [núcleo](programa/impeto/core.py) e [instruções de reprodução](documentos/VERIFICACAO-D1.md).

R1 parcial (fila finita e estado); R2 parcial (checkpoint/retomada manual); R3 parcial (integração local direta). DAG, lease distribuído, cancelamento, múltiplos nós e BIM ainda pendentes.
