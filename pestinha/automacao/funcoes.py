"""Catálogo das funções do Núcleo: o que cada parte do app faz, em uma linha, para o pedido ser entendido."""

FUNCOES = {
    "musica": "Controla a música do Spotify: tocar, pausar, próxima ou anterior.",
    "ilha_midia": "Cartão de música na ilha.",
    "letras_online": "Letras com tempo (LRCLIB) da música.",
    "travessuras": "Memes, fotos e bilhetes do pet (interruptor geral).",
    "escuta_jorge": "Escuta contínua da palavra de ativação.",
    "abrir_app": "Abre um aplicativo instalado no Windows.",
    "fechar_app": "Fecha um aplicativo (pede confirmação).",
    "capturar_tela": "Tira um print da tela e salva em Imagens.",
    "hora": "Diz que horas e que dia são agora.",
    "resumo_dia": "Resumo do dia falado: hora, lembretes de hoje, tempo de tela e manchetes.",
    "status_pc": "Uso do PC: CPU, memória, disco e bateria.",
    "volume": "Volume do PC: subir, descer, definir nível ou mudo.",
    "brilho": "Brilho da tela em notebooks.",
    "bloquear": "Bloqueia a tela do PC na hora.",
    "energia": "Desliga ou reinicia o PC com 30 segundos de margem.",
    "traduzir": "Traduz um texto para outro idioma (pt, en, es, fr, de, it, ja, ko, zh).",
    "tradutor": "Aba de tradução rápida na ilha compacta.",
    "tela_teclas": "Pressiona teclas/atalhos na janela ativa (enter, setas, ctrl+c, alt+tab...).",
    "tela_rolar": "Rola a janela ativa para cima ou para baixo.",
    "tela_apontar": "Clique do mouse real no centro de um elemento pelo nome.",
    "telegram_enviar": "Envia mensagem para um chat do seu Telegram (canal precisa estar ligado no Hub).",
    "piloto": "Modo Piloto: dirige a tela sozinho até concluir o objetivo (precisa estar ligado no Hub).",
    "chat": "Conversa escrita com o Núcleo.",
    "hub": "Hub de funções: ligar e desligar tudo.",
    "fluxos": "Fluxos de automação: gatilhos e ações.",
    "notas": "Bloco de notas da ilha compacta.",
    "calendario": "Calendário e lembretes em linguagem natural.",
    "prateleira": "Prateleira de arquivos e fotos.",
    "wallpapers": "Troca de fundos.",
    "clipboard": "Histórico do que você copiou (só texto).",
    "controles": "Volume, brilho e atalhos do sistema.",
    "tempo": "Tempo de tela por programa.",
    "tarefas": "Processos que mais usam CPU e memória.",
    "ferramentas": "Capturas e conversão de imagens e áudio.",
    "notificacoes": "Notificações do Windows.",
    "personas": "Pet e Jorge: escolha, interações e aparência.",
}


def descricao(funcao):
    return FUNCOES.get(funcao, "")
