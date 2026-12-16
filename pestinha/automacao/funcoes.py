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
    "chat": "Conversa escrita com o Jorge.",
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
    "personas": "Pet (Bryan) e Jorge: escolha, interações e aparência.",
}


def descricao(funcao):
    return FUNCOES.get(funcao, "")
