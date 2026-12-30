# ÍMPETO — arquitetura lógica D21

29/12/2026. Candidato `0.1.0-d21.candidate.1`.

Conservar a missão quando o adaptador escolhido não está disponível. A lógica de proatividade não deve trocar de ambiente nem interpretar ausência de resposta como sucesso. Nenhuma alteração no núcleo do ÍMPETO foi necessária.

## Decisões

| Regra | Decisão |
|---|---|
| Seleção | Operador configura o serviço; missão e catálogo não inferem autorização de plataforma. |
| Unavailable | Worker Windows em Linux retorna unavailable; despacho permanece dispatching, dependente pending. |
| Retomada | Lookup indisponível não confirma ausência. Nova tentativa autorizada não consome tentativa extra nem troca para POSIX. |

## Fluxograma

![Fluxo D21](diagramas/D21-logica.png)

Fontes [DOT](diagramas/D21-logica.dot) e [Mermaid](diagramas/D21-logica.mmd).

## Escopo e evidência

O candidato exige Windows nativo, configuração local aprovada, raiz absoluta em disco fixo NTFS, identidade de volume/arquivo explícita, missão estática e somente leitura. Seis capacidades existentes (SHA-256, tamanho, ocorrências, linhas, palavras e estatísticas); oito critérios. Não inclui listagem, busca dinâmica, escrita, shell, rede ou aprendizado operacional Windows. O perfil padrão POSIX e seus vínculos históricos permanecem.

183/183 testes (182 anteriores + 1 novos). 412 testes locais: 397 regressões da D20 e 15 novos casos. Três verificações D0 de formato. Os testes do novo perfil usam doubles da API ou a recusa real em Linux; não comprovam a execução Win32.

| Componente | Cobertura |
|---|---|
| Núcleo | core.py, IPC D17/D20 preservados |
| Teste real | Subprocesso Windows candidato recusado em Linux; nenhum banco Executor criado. |
| Tela D14 | Central de missão e Mesa lógica: indisponível, tentativa conservada e dependente pendente. |

Ensaio exemplos/windows_d21_lab.py --allow-native: bancada de fixtures temporárias com RPC real, oito critérios previstos, dependência, rejeição de caminho não concedido, hardlink, raiz divergente e replay/lookup. Executado neste host: exit 2, executed=false, homologated=false. Sondas D9/D10 continuam separadas.

Sem homologação nativa, nenhuma alegação de segurança absoluta, proteção contra adulteração arbitrária de SQLite ou prazo rígido durante chamadas síncronas. O banco candidato não aceita o vínculo POSIX. Telas D14 continuam maquetes; BIM/CAIN/Gerente e macOS não homologados. Sem merge, instalação, migração ou novo efeito.

Referências técnicas: [Microsoft — BY_HANDLE_FILE_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information), [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew), [NtCreateFile](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntcreatefile). O identificador de 64 bits não é suficiente em ReFS; restringir o candidato a NTFS.


## Evidência nativa — 29/12/2026

- [CI 52571641639](https://github.com/douglascorreacavasso/EXECUTOR-UNIVERSAL/actions/runs/52571641639): falha por divergência do caminho final da raiz temporária. Resolução do caminho físico da fixture antes da concessão explícita; regra do adaptador mantida.
- [CI 52571930105](https://github.com/douglascorreacavasso/EXECUTOR-UNIVERSAL/actions/runs/52571930105): falha na limpeza da fixture devido a conexão SQLite aberta. Fechamento explícito antes de remover a pasta.
- [CI 52572130049](https://github.com/douglascorreacavasso/EXECUTOR-UNIVERSAL/actions/runs/52572130049): **sucesso** em Windows real (runner GitHub, Python 3.12), commit `a85e14c82a462f5e814e0ca5f634722b221cd4f3`: executed=true, criteria=8, capabilities=6, receipts=8, hardlink_refused=true, replay_unchanged=true, root_mismatch_denied=true, homologated=false.

As duas correções limitaram-se ao script de bancada. A regressão local do Executor após os ajustes confirmou 128/128. A tríade completa ainda não foi executada nativamente no Windows; Windows de produção, GUI e BIM/CAIN/Gerente continuam não homologados. O próximo gate é a integração dos três componentes no Windows autorizado, sem novas capacidades.
