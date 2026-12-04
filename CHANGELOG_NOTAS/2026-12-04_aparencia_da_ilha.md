# Aparência da ilha (etapa C do novo layout)

Referência: a seção "Réglages" do protótipo do Coucou usa interruptores simples para o aspecto da ilha.

- `pestinha/config.py`: três permissões novas, `ilha_mascote`, `ilha_relogio` e `ilha_midia`, todas `True` por padrão. Listadas no grupo "Ilha" das Configurações do Qt.
- `pestinha/ui/web_bridge.py`: `acao` grava o valor pedido pela página (`APARENCIA_ILHA`); o snapshot envia os três estados.
- `pestinha/ui/web/index.html`: seção "Aparência da ilha" no painel de controles, com três chips `data-acao`.
- `pestinha/ui/web/ilha.js`: `aplicarAparencia()` esconde rosto e relógio; `pintarMidia()` respeita o interruptor do cartão sem perder a última faixa, então ligar de volta mostra a música já lida.
- `tests/test_web_island.py`: gravação do valor pedido, padrão ligado e presença nas configurações.

Limites:
- A ilha nativa (fallback sem WebEngine) não recebe esses interruptores; eles valem só para a ilha em WebEngine.
- Cores e escala da ilha ficaram de fora desta etapa; seguem como próximo passo.
