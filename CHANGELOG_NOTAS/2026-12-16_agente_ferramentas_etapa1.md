# Agente: registro de ferramentas e laço com permissões (etapa 1)

- `pestinha/automacao/ferramentas_agente.py`: registro de ferramentas com nível de permissão
  (livre, pergunta uma vez por sessão, sempre pergunta) e o laço `executar_plano`, com limite de passos.
- Ferramenta desconhecida é recusada; ferramenta sem permissão é pulada e registrada.
- Testes: `tests/test_agente_ferramentas.py`.
- Próximo: ligar ferramentas reais (música, Hub, auditoria, catálogo) e o modelo como planejador.
- Ferramentas de consulta ligadas ao app (`construir_registro`): `listar_funcoes`, `ver_auditoria`,
  `pedidos_anotados`, `musica_atual`. Todas livres (só leem). Testes em `tests/test_agente_ferramentas.py`.
- Ferramentas de ação com permissão (`construir_registro_completo`): `musica_controlar` (livre),
  `abrir_app` e `capturar_tela` e `hub_alternar` (pergunta uma vez), `fechar_app` (sempre pergunta).
  Todas passam pelo mesmo executor de ações do Núcleo.
- `plano_do_modelo`: lê o JSON `{"passos": [...]}` do modelo; formato inválido vira plano vazio.
- `executar_plano_com_pausa`: roda os passos livres e para no primeiro que pede permissão; com `aprovar=True`, segue.
- `prompt_plano`: mensagens para o modelo local montar o plano só com as ferramentas do registro.
- Ligação ao Núcleo: pedido de ação que o escolhedor de ação não reconhece vai para o plano do modelo.
  O plano roda os passos livres e, no primeiro que pede permissão, mostra o balão com Confirmar/Cancelar.
  Confirmar continua o plano a partir desse passo; Cancelar descarta.
- `validar_cfg`: confere ação, opções e campos contra o catálogo antes de executar. Opções de música
  são comparadas pelo `id` (antes a validação comparava o dicionário inteiro e recusava "proxima").
- Plano inválido ou vazio vira pedido anotado, como antes.
- Testes: `tests/test_agente_ferramentas.py` (14 testes). Os de voz, comando, intenção e ilha passaram.
  `test_grade_termina_arrasto_quando_o_soltar_se_perde` falha também no código anterior (instabilidade do WebEngine).
