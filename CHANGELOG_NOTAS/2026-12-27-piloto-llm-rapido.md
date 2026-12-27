# Piloto usa o modelo rápido

- Cada passo do Piloto chamava o provedor do chat (NVIDIA levava de 20 a 47 s por passo).
- Com chave GLM configurada o Piloto pergunta primeiro a ela (~7 s medidos); sem resposta, cai no provedor do chat.
- Nenhum modelo menor do catálogo NVIDIA respondeu nos testes (404 ou timeout), então o provedor NVIDIA segue com o lightning-30b.
