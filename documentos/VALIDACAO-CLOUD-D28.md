# D28 — gate de integração portátil dos três candidatos

Base de 31/12/2026: ÍMPETO 0760bb6e72e8721d6603466fb85ddcbed709ebd7; EXEGESE db22548cb1d124191d5e4c174feed0df36417a8b; Executor 34aa0c3ab208afc69506f96478467e46c6148393. Os commits são os heads D28 observados, não apenas os pins mais antigos usados nas provas independentes.

## Validação local na nuvem Linux, Python 3.12

- ÍMPETO 219/219 casos de integração, com workers locais reais em diretórios temporários, fixtures e provedores simulados onde previsto.
- EXEGESE 105/105 casos de interpretação; Executor 145/145 casos, incluindo 13 de backend/parser D28 simulado.
- Gate novo 4/4: igualdade dos 3 manifests, versão, 12 schemas e 6 módulos compartilhados (hash exato); recusa de deriva de schema, lógica, recibo e versão.
- Além de 473 execuções de unittest, cada uma das 3 baterias de contratos passou (schemas, exemplos, negativos, SHA e correlação).

Novo workflow em Ubuntu fixa os dois peers exatos e repete as três baterias. Também foram propostos gates próprios portáteis em EXEGESE e Executor. O gate é consultivo e de engenharia, não concede autorização, não aciona missões reais, nem publica ou executa código de produção. Windows NTFS real, GUI e instalação física são separados. Nenhum runtime alterado, nenhuma promoção automática.
