# Agente: registro de ferramentas e laço com permissões (etapa 1)

- `pestinha/automacao/ferramentas_agente.py`: registro de ferramentas com nível de permissão
  (livre, pergunta uma vez por sessão, sempre pergunta) e o laço `executar_plano`, com limite de passos.
- Ferramenta desconhecida é recusada; ferramenta sem permissão é pulada e registrada.
- Testes: `tests/test_agente_ferramentas.py`.
- Próximo: ligar ferramentas reais (música, Hub, auditoria, catálogo) e o modelo como planejador.
- Ferramentas de consulta ligadas ao app (`construir_registro`): `listar_funcoes`, `ver_auditoria`,
  `pedidos_anotados`, `musica_atual`. Todas livres (só leem). Testes em `tests/test_agente_ferramentas.py`.
