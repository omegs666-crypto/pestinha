# Hub: aba "IAs e modelos" estilo Coucou + chaves que voltaram a funcionar

## Novo grupo lateral "IAs e modelos" (entre Jorge e Abas)
Três cards no modelo das telas do Coucou:
- **Chaves de API**: Z.ai (GLM) e OpenRouter — ponto colorido, campo senha,
  Salvar e ponto de status (verde = chave salva neste PC). Seletor "Cérebro do
  Núcleo" + campos de modelo do provedor ativo.
- **Modelos locais**: Ollama (Em uso / Conectar-Desconectar = troca
  provedor_llm), campo "Baixar modelo" (ollama pull com progresso), chips dos
  modelos instalados, LM Studio e OpenAI-compatível desabilitados ("em breve"
  — o backend só fala Ollama).
- **Suas assinaturas de IA**: Claude Code, Gemini, Codex, Cursor, Copilot e
  Devin — detecção REAL via shutil.which (novo slot `clis_ia` na ponte);
  Devin mostra "Encontrado no PC" + chip "Integração em breve"; botão
  "Verificar de novo" refaz a detecção.

## Correções
- As linhas de chave usavam `ponte` fora de escopo — salvar quebrava com
  ReferenceError. Reescritas dentro de `pintarIas` usando `enviarDefinicao`.
- Os itens de provedor saíram do grupo Núcleo (ficam só as permissões de
  ferramentas).
- hub.css: bloco `.hub-card`/`.prov-*`; ícone quadrado azul para o grupo.

Verificado ao vivo: 3 cards renderizam, Ollama "Em uso", Cursor e Devin
detectados, Z.ai/OpenRouter com status verde (chaves salvas).
