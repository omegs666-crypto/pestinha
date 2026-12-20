# WhatsApp Web opcional em segundo plano

## O que mudou
- Adicionado transporte opcional `WhatsApp Web (experimental)` no menu ⋮ do chat; `WhatsApp Desktop` segue como padrão e continua disponível.
- O pareamento abre uma janela dedicada com `web.whatsapp.com` e QR. A sessão/cookies persistem apenas em `memory/whatsapp-web-profile/`, usando perfil QtWebEngine isolado da ilha. Depois de pareado, a página pode ficar oculta enquanto o Pestinha prepara mensagens.
- O transporte Web é selecionado explicitamente e não troca sozinho no meio de uma prévia. Pedido sem sessão abre a tela para conectar e não cria confirmação; é necessário repetir o pedido depois do pareamento.
- O preparo busca apenas o contato solicitado, não lê histórico e só escreve quando encontra um único nome compatível, conversa correta e compositor vazio. Falha de origem, login, seletores, ambiguidade ou leitura não escreve nem envia.
- A prévia existente continua mostrando destinatário e texto. Só o botão `Confirmar` inicia o envio; o backend verifica novamente origem, contato e texto antes de invocar o botão de enviar. Cancelar nunca chama o envio.
- Não adicionadas bibliotecas de terceiros. A troca com QWebEngine ocorre por sinais/slots no thread da interface. As validações de origem são HTTPS e host exatos (`web.whatsapp.com`).

## Riscos e limites
- Usa a interface de consumidor do WhatsApp Web, não a API oficial. A automação não oficial pode violar os termos, ter a conta restringida e quebrar quando o site mudar; por isso é opt-in e rotulada experimental.
- O QR é visível na primeira conexão (e quando a sessão expira). Não foi pareado nesta execução; o fluxo real com a conta e o DOM de produção ainda precisa de validação pelo usuário.
- A view oculta funcionou nos testes locais de DOM, mas o funcionamento invisível com a sessão real só pode ser confirmado depois do pareamento. Se a página do WhatsApp mudar, o código falha fechado e o usuário pode voltar ao transporte Desktop.
- Cookies ficam no perfil local do QtWebEngine e são dados de autenticação sensíveis; não são copiados para `permissions.json`, changelog ou logs.
- Nenhuma mensagem real foi enviada durante implementação e testes.

## Verificação
- Suíte focada WhatsApp/WebEngine: 114 aprovados, 1 ignorado, 1 teste flaky de arrasto/GPU desmarcado para a verificação focada.
- Suíte completa (`py -3.14 -m pytest -v`): 891 aprovados, 6 ignorados, 5 falhas — destas, `test_botoes_de_confirmacao_estao_na_ilha` era uma asserção desatualizada pelo commit e91d0cf (`a.confirmar` → `item.confirmar`; corrigida, arquivo todo passa: 43/43). As demais são falhas já conhecidas e não relacionadas: `test_camadas_so_importam_de_baixo` (violação pré-existente `sense/tela.py` importa `mind`), `test_nenhum_texto_visivel_chama_o_pet_de_bryan_no_codigo` (texto legado), `test_inicio_organiza_modulos_em_grade` e `test_grade_termina_arrasto_quando_o_soltar_se_perde` (instáveis de WebEngine/GPU — o de grade passa isolado).
- Durante a suíte foi encontrada e corrigida uma regressão real: o perfil persistente do WhatsApp Web travava `memory/` e fazia "apagar tudo" abrir um QMessageBox modal (travou a suíte). Agora o perfil/página só são criados ao usar o transporte Web (lazy), com nome único por diretório, e `wipe_all_data` encerra a ilha e libera os objetos WebEngine antes de apagar a pasta. `test_10_apagar_dados_e_rodar_um_quadro_nao_recria_pasta` passa.
- `node --check pestinha/ui/web/ilha.js`, `py_compile` dos módulos alterados e `git diff --check`: exit 0.
