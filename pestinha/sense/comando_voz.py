"""Palavra de ativação "Ok Nucleo": separa o comando da frase que a começa com essa palavra."""

import re
import unicodedata

PALAVRA_DE_ATIVACAO = ("nucleo",)
PRIMEIRAS_PALAVRAS = {"ok", "okay"}
ENDERECOS = {"nucleo", "jorge"}
ENDERECOS_CHAT = {"chat", "chate", "chati", "chet", "tchat", "xat", "shat"}   # como o reconhecedor costuma ouvir "chat"


def _normalizar(texto):
    sem_apostrofo = texto.replace("'", "").replace("’", "")
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", sem_apostrofo) if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", sem_acento.casefold())


def extrair_comando(texto, enderecos=ENDERECOS):
    """Devolve o que vem depois de "Ok Nucleo" (vazio se só falou a palavra); None se não começou com ela."""
    if not isinstance(texto, str):
        return None
    limpo = texto.strip()
    palavras = limpo.split()
    if len(palavras) < 2:
        return None
    primeira, segunda = (_normalizar(p).strip() for p in palavras[:2])
    if primeira not in PRIMEIRAS_PALAVRAS or segunda not in enderecos:
        return None
    return " ".join(palavras[2:])


PERGUNTAS = ("o que", "qual", "quais", "quem", "quando", "onde", "quanto", "quantos", "quantas",
             "como", "por que", "porque", "explica", "me explica", "me conta")
CONFIRMACOES = {"confirma", "confirmo", "sim", "pode", "pode fazer", "faz", "faz isso"}
PALAVRAS_MUSICA = {"musica", "pausa", "pausar", "pause", "para", "parar", "toca", "tocar", "play",
                   "proxima", "pula", "pular", "anterior"}


def normalizado(texto):
    return " ".join(_normalizar(texto).split())


def eh_pergunta(comando):
    texto = normalizado(comando)
    return comando.strip().endswith("?") or any(texto == p or texto.startswith(p + " ") for p in PERGUNTAS)


def eh_confirmacao(comando):
    return normalizado(comando) in CONFIRMACOES


ARTIGOS = {"o", "a", "os", "as", "um", "uma"}
FUNCOES_VOZ = {"travessuras": "travessuras", "letras": "letras_online", "escuta": "escuta_jorge",
               "cartao": "ilha_midia", "musica": "ilha_midia"}


def _nome_do_app(palavras):
    if palavras and palavras[0] in ARTIGOS:
        palavras = palavras[1:]
    return " ".join(palavras)


APARELHOS = {"pc", "computador", "notebook", "maquina", "windows", "sistema"}
_SOBE = {"aumenta", "aumentar", "aumente", "sobe", "subir", "alto", "alta"}
_DESCE = {"diminui", "diminuir", "abaixa", "abaixar", "baixo", "baixa"}


def _nivel_dito(palavras):
    for palavra in palavras:
        if palavra.isdigit():
            return int(palavra)
    return {"maximo": 100, "metade": 50, "minimo": 0}.get(next(
        (p for p in palavras if p in {"maximo", "metade", "minimo"}), ""))


def _acao_controle(palavras, nome):
    """'volume 50', 'aumenta o brilho', 'tira o som' → {"acao": nome, "comando": ...}."""
    conjunto = set(palavras)
    if conjunto & {"desmuta", "desmute"}:
        return {"acao": nome, "comando": "desmudo"}
    if nome == "volume" and (conjunto & {"mudo"} or
                             (conjunto & {"som", "volume"} and conjunto & {"tira", "tirar", "corta", "cortar",
                                                                          "desliga", "desligar", "sem"})):
        return {"acao": "volume", "comando": "mudo"}
    nivel = _nivel_dito(palavras)
    if nivel is not None:
        return {"acao": nome, "comando": "definir", "nivel": nivel}
    if conjunto & _SOBE:
        return {"acao": nome, "comando": "subir"}
    if conjunto & _DESCE:
        return {"acao": nome, "comando": "descer"}
    return {"acao": nome, "comando": "ver"}


TECLA_FALADA = {
    "ctrl": "ctrl", "control": "ctrl", "controle": "ctrl", "alt": "alt", "shift": "shift",
    "win": "win", "windows": "win", "super": "win",
    "enter": "enter", "entra": "enter", "esc": "esc", "escape": "esc", "espaco": "espaco",
    "tab": "tab", "backspace": "backspace", "apagar": "backspace",
    "delete": "delete", "del": "delete", "deleta": "delete",
    "cima": "cima", "baixo": "baixo", "esquerda": "esquerda", "direita": "direita",
    "home": "home", "inicio": "home", "end": "end", "fim": "end",
    "pageup": "pageup", "pagedown": "pagedown",
    "f1": "f1", "f2": "f2", "f3": "f3", "f4": "f4", "f5": "f5", "f6": "f6",
    "f7": "f7", "f8": "f8", "f9": "f9", "f10": "f10", "f11": "f11", "f12": "f12",
}
TECLA_RUIDO = {"tecla", "teclas", "seta", "setas", "pra", "para", "pro", "de", "a", "o", "as", "com"}


def _sequencia_teclas(palavras):
    """'ctrl z' → 'ctrl+z'; 'seta pra direita' → 'direita'. None se alguma palavra não é tecla."""
    if not palavras:
        return None
    teclas = []
    for p in palavras:
        if p in TECLA_RUIDO:
            continue
        if p in TECLA_FALADA:
            teclas.append(TECLA_FALADA[p])
        elif len(p) == 1 and p.isalnum():
            teclas.append(p)
        else:
            return None
    return "+".join(teclas) if teclas else None


def acao_para(comando):
    """O comando vira uma ação do catálogo (música, abrir ou fechar app); None se não reconhece."""
    palavras = normalizado(comando).split()
    if not palavras:
        return None
    conjunto = set(palavras)
    if "print" in palavras or ("captura" in palavras and "tela" in palavras):
        return {"acao": "capturar_tela"}
    # comandos instantâneos do PC (respondem na hora, sem passar pelo modelo nem pelos Fluxos)
    if conjunto & {"resumo", "resuma"} and conjunto & {"dia", "manha", "tarde"}:
        return {"acao": "resumo_dia"}
    if "horas" in conjunto or (conjunto & {"hora", "dia", "data"} and conjunto & {"que", "qual", "hoje", "agora"}):
        return {"acao": "hora"}
    if conjunto & {"desligamento"} and conjunto & {"cancela", "cancelar", "aborta", "abortar"}:
        return {"acao": "energia", "comando": "cancelar"}
    if palavras[0] in {"desliga", "desligar", "reinicia", "reiniciar"} and conjunto & APARELHOS:
        return {"acao": "energia", "comando": "reiniciar" if palavras[0].startswith("re") else "desligar",
                "sensivel": True}
    if palavras[0] in {"bloqueia", "bloquear", "trava", "travar", "tranca", "trancar"} and \
            conjunto & (APARELHOS | {"tela"}):
        return {"acao": "bloquear"}
    if "volume" in conjunto or conjunto & {"mudo", "desmuta", "desmute"} or \
            ("som" in conjunto and conjunto & {"tira", "tirar", "corta", "cortar", "sem"}):
        return _acao_controle(palavras, "volume")
    if "brilho" in conjunto:
        return _acao_controle(palavras, "brilho")
    if conjunto & {"status", "desempenho", "uso", "saude", "consumo"} and conjunto & APARELHOS or \
            {"como", "ta", "o", "pc"}.issubset(conjunto) or {"como", "esta", "computador"}.issubset(conjunto):
        return {"acao": "status_pc"}
    if palavras[0] in {"liga", "ligar", "desliga", "desligar"}:
        funcao = next((f for p, f in FUNCOES_VOZ.items() if p in palavras), None)
        if funcao:
            return {"acao": "hub_alternar", "funcao": funcao, "valor": "true" if palavras[0].startswith("liga") else "false"}
    if palavras[0] in {"clica", "clicar", "clique"}:
        return {"acao": "clique"}
    direto = {"desfaz": "ctrl+z", "desfazer": "ctrl+z", "refaz": "ctrl+y", "refazer": "ctrl+y",
              "copia": "ctrl+c", "copiar": "ctrl+c", "cola": "ctrl+v", "colar": "ctrl+v",
              "recorta": "ctrl+x", "recortar": "ctrl+x", "salva": "ctrl+s", "salvar": "ctrl+s",
              "maximiza": "win+cima", "maximizar": "win+cima"}
    if palavras[0] in direto:
        return {"acao": "tecla", "sequencia": direto[palavras[0]]}
    if "aba" in conjunto or "abas" in conjunto:
        if conjunto & {"fecha", "fechar"}:
            return {"acao": "tecla", "sequencia": "ctrl+w"}
        if conjunto & {"reabre", "reabrir", "reabrindo"}:
            return {"acao": "tecla", "sequencia": "ctrl+shift+t"}
        if conjunto & {"proxima", "seguinte", "avanca", "avancar"}:
            return {"acao": "tecla", "sequencia": "ctrl+tab"}
        if conjunto & {"anterior", "volta", "voltar", "volte"}:
            return {"acao": "tecla", "sequencia": "ctrl+shift+tab"}
        if conjunto & {"nova", "novo", "cria", "criar", "abre", "abrir"}:
            return {"acao": "tecla", "sequencia": "ctrl+t"}
    if "zoom" in conjunto:
        if conjunto & {"aumenta", "aumentar", "mais", "maior"}:
            return {"acao": "tecla", "sequencia": "ctrl+igual"}
        if conjunto & {"diminui", "diminuir", "menos", "menor"}:
            return {"acao": "tecla", "sequencia": "ctrl+menos"}
        if conjunto & {"normal", "reseta", "resetar", "padrao", "zerar", "zera"}:
            return {"acao": "tecla", "sequencia": "ctrl+0"}
    if conjunto & {"seleciona", "selecionar"} and conjunto & {"tudo", "todo", "todas", "inteiro", "inteira"}:
        return {"acao": "tecla", "sequencia": "ctrl+a"}
    if conjunto & {"apaga", "apagar", "deleta", "deletar"} and conjunto & {"tudo", "todo", "todas"}:
        return {"acao": "tecla", "sequencia": "ctrl+a,delete"}
    if palavras[0] in {"pula", "pular", "vai", "va"} and conjunto & {"fim", "final"}             and conjunto & {"pro", "pra", "para", "ate", "do"}:
        return {"acao": "tecla", "sequencia": "ctrl+end"}
    if palavras[0] in {"pula", "pular", "vai", "va"} and conjunto & {"inicio", "comeco"}             and conjunto & {"pro", "pra", "para", "ate", "do"}:
        return {"acao": "tecla", "sequencia": "ctrl+home"}
    if conjunto & {"troca", "trocar", "alterna", "alternar"} and "janela" in conjunto             and conjunto & {"de", "a", "da"}:
        return {"acao": "tecla", "sequencia": "alt+tab"}
    if conjunto & {"printa", "printar", "screenshot"} or (conjunto & {"captura", "capturar"} and "tela" in conjunto):
        return {"acao": "capturar_tela"}
    if palavras[0] in {"aperta", "aperte", "pressiona", "pressione", "apertaai"}:
        seq = _sequencia_teclas(palavras[1:])
        return {"acao": "tecla", "sequencia": seq} if seq else None
    if palavras[0] in {"foca", "foco", "focar"} or             (palavras[0] in {"vai", "va", "muda", "mudar", "alterna", "alternar", "troca", "trocar"}             and conjunto & {"pro", "pra", "para", "no", "na", "em"}):
        resto = [p for p in palavras[1:] if p not in ARTIGOS | {"no", "na", "pro", "pra", "para", "em", "janela", "janelas", "o", "a", "do", "da", "app", "aplicativo"}]
        return {"acao": "focar_janela", "app": " ".join(resto)} if resto else None
    if {"janela", "janelas"} & conjunto and "monitor" in conjunto and             conjunto & {"joga", "jogue", "move", "mova", "manda", "mande", "leva", "leve", "jogar", "mover", "passa", "passe", "passar"}:
        lado = "esquerda" if conjunto & {"esquerda", "esquerdo"} else "direita"
        return {"acao": "janela_monitor", "lado": lado}
    if {"janela", "tela"} & conjunto and "monitor" in conjunto and             conjunto & {"move", "mova", "mover", "passa", "passar"}:
        lado = "esquerda" if conjunto & {"esquerda", "esquerdo"} else "direita"
        return {"acao": "janela_monitor", "lado": lado}
    if {"janela", "tela"} & conjunto and "monitor" not in conjunto and             conjunto & {"divide", "dividir", "encaixa", "encaixar", "joga", "jogar", "jogue", "move", "metade"} and             conjunto & {"esquerda", "direita"}:
        lado = "esquerda" if conjunto & {"esquerda", "esquerdo"} else "direita"
        return {"acao": "tecla", "sequencia": "win+" + lado}
    if conjunto & {"minimiza", "minimizar", "restaura", "restaurar", "desmaximiza"} and             {"janela", "essa", "isso", "atual"} & conjunto:
        return {"acao": "tecla", "sequencia": "win+baixo"}
    if {"janela", "janelas"} & conjunto and conjunto & {"nova", "novo", "cria", "criar"} and "monitor" not in conjunto:
        return {"acao": "tecla", "sequencia": "ctrl+n"}
    if (conjunto & {"area", "trabalho", "desktop"} and palavras[0] in {"mostra", "mostrar", "limpa", "limpar"}) or             (palavras[0] in {"minimiza", "minimizar", "esconde", "esconder"} and conjunto & {"tudo", "todas", "janelas"}):
        return {"acao": "tecla", "sequencia": "win+d"}
    if palavras[0] in {"fecha", "fechar"} and ({"janela", "janelas", "tela"} & conjunto or {"essa", "isso"} & conjunto):
        return {"acao": "janela_fechar", "app": "a janela atual", "sensivel": True}
    if palavras[0] in {"fecha", "fechar"}:
        app = _nome_do_app(palavras[1:])
        return {"acao": "fechar_app", "app": app, "sensivel": True} if app else None
    if palavras[0] in {"digita", "digite", "escreva", "escreve"}:
        partes = str(comando).split(None, 1)
        texto = partes[1] if len(partes) > 1 else ""
        texto = re.sub(r"^(?:pra|para)\s+mim[\s,:.-]*", "", texto.strip())
        texto = texto.lstrip(":,- ").strip()
        return {"acao": "digitar_texto", "texto": texto} if texto else None
    if palavras[0] in {"abre", "abrir", "abra", "inicia", "iniciar", "inicie", "joga", "jogar", "executa", "executar"}:
        app = _nome_do_app(palavras[1:])
        return {"acao": "abrir_app", "app": app, "sensivel": False} if app else None
    verbo_musica = palavras[0] in {"pausa", "pause", "toca", "tocar", "play", "proxima", "pula", "pular", "anterior", "para", "parar"}
    if ("musica" in palavras) or (verbo_musica and PALAVRAS_MUSICA.intersection(palavras)):
        if {"proxima", "pula", "pular"}.intersection(palavras):
            return {"acao": "musica", "comando": "proxima"}
        if "anterior" in palavras:
            return {"acao": "musica", "comando": "anterior"}
        return {"acao": "musica", "comando": "tocar_pausar"}
    return None


DESCANSO = {"pode dormir", "pode descansar", "pode parar", "tchau", "encerra", "dorme",
            "para de ouvir", "para de escutar", "para de me ouvir", "para de me escutar",
            "vai dormir", "fica quieto", "fica quieta", "cala a boca", "silencio",
            "para de falar", "para de conversar"}
ACORDAR = {"acorda", "acordar", "acorda jorge", "acorde", "acorda nucleo", "desperta",
           "despertar", "bom dia", "volta jorge"}
RUIDOS = {"obrigado", "obrigada", "obrigado por assistir", "thank you", "thanks", "you",
          "legendas", "legendas pela comunidade", "amara", "amara org", "hmm", "hm",
          "ah", "uh", "uhm", "ahn", "ha", "e", "ai", "aff", "shh"}
TAREFAS = {"analisa", "analise", "analisar", "resuma", "resumir", "revise", "revisar", "organize", "organizar",
           "leia", "le"}


def eh_descanso(comando):
    texto = normalizado(comando)
    if texto in DESCANSO:
        return True
    return bool(re.search(r"\b(volta|volte|pode|vai|dorme|descansa)\b.*\b(dormir|descansar)\b", texto))


def eh_tarefa(comando):
    palavras = normalizado(comando).split()
    return bool(palavras) and palavras[0] in TAREFAS


def eh_acordar(comando):
    """"Ok Nucleo, acorda": tira o Núcleo do modo quieto."""
    return normalizado(comando) in ACORDAR


def eh_ruido(texto):
    """Transcrição de respiração/ambiente (o reconhecedor inventa 'obrigado', 'legendas', 'hmm'
    em silêncio): não vale seguir conversa com isso. Duas letras ou menos também são ruído."""
    t = normalizado(texto)
    return not t or len(t) <= 2 or t in RUIDOS


LEITURA = {"le", "leia", "abre", "abra"}


def nome_arquivo_pedido(comando):
    """'lê o arquivo relatorio' → 'relatorio'; None se o comando não pede um arquivo."""
    palavras = normalizado(comando).split()
    if len(palavras) < 3 or palavras[0] not in LEITURA or "arquivo" not in palavras:
        return None
    resto = palavras[palavras.index("arquivo") + 1:]
    return " ".join(resto) if resto else None


def passos_voz(comando):
    """'pausa a música e abre o calendário' → dois passos, se os dois forem ações conhecidas; senão, um só."""
    partes = [p.strip() for p in re.split(r"\s+e (?:depois )?", str(comando)) if p.strip()]
    if len(partes) > 1 and all(acao_para(p) is not None for p in partes):
        return partes
    return [comando]


def tirar_endereco(texto):
    """Tira o endereço do começo do pedido: 'nucleo, toca música' → 'toca música' (também 'Jorge' e 'ok ...')."""
    palavras = str(texto).strip().split()
    while len(palavras) > 1 and _normalizar(palavras[0]).strip() in PRIMEIRAS_PALAVRAS | ENDERECOS:
        palavras = palavras[1:]
    return " ".join(palavras)


NOMES_FUNCOES = {"travessuras": "as travessuras", "letras_online": "as letras online",
                 "escuta_jorge": "a escuta", "ilha_midia": "o cartão de música"}

# Ações instantâneas que podem responder uma pergunta (fura a fila antes do modelo).
PERGUNTA_ACOES = {"hora", "resumo_dia", "status_pc"}


def pergunta_acao(acao):
    """Pergunta falada na confirmação de uma ação sensível (fechar app, desligar o PC)."""
    if acao.get("acao") == "energia":
        return {"desligar": "Quer que eu desligue o computador?",
                "reiniciar": "Quer que eu reinicie o computador?",
                "cancelar": "Quer que eu cancele o desligamento?"}.get(acao.get("comando"), "Posso confirmar?")
    if acao.get("acao") == "bloquear":
        return "Quer que eu bloqueie a tela?"
    return f"Quer que eu feche {acao.get('app', 'isso')}?"


def resposta_acao(acao, criou=False):
    """O que o Núcleo fala depois de executar: diz o que foi feito; o fluxo só é citado na primeira criação."""
    tipo = acao.get("acao")
    if tipo == "musica":
        texto = {"proxima": "Pulei para a próxima música.", "anterior": "Voltei para a faixa anterior."}.get(
            acao.get("comando"), "Pronto, alternei a reprodução.")
    elif tipo == "abrir_app":
        texto = f"Abrindo {acao.get('app', '')}."
    elif tipo == "fechar_app":
        texto = f"Fechando {acao.get('app', '')}."
    elif tipo == "capturar_tela":
        texto = "Print salvo na pasta Imagens."
    elif tipo == "hub_alternar":
        nome = NOMES_FUNCOES.get(acao.get("funcao"), "a função")
        texto = f"{'Liguei' if acao.get('valor') == 'true' else 'Desliguei'} {nome}."
    else:
        texto = "Feito."
    return texto + " Também criei esse comando no Fluxos para repetir depois." if criou else texto


PILOTO_PARAR = {"para o piloto", "para piloto", "parar piloto", "parar o piloto",
                "cancela piloto", "cancelar piloto", "cancela o piloto", "cancelar o piloto",
                "encerra o piloto", "encerrar piloto", "sai do piloto", "sair do piloto",
                "desliga o piloto", "desligar piloto",
                "sai do modo piloto", "sair do modo piloto", "desliga o modo piloto", "desligar modo piloto",
                "para o modo piloto", "parar modo piloto", "encerra o modo piloto", "cancela o modo piloto"}


def pedido_modo_piloto(comando):
    """'entrar em modo piloto' → ""; 'modo piloto, abre o chrome' → 'abre o chrome'; None se não entra no modo.

    'piloto, ...' sem "modo" nem verbo continua sendo um objetivo único (objetivo_piloto).
    """
    if normalizado(comando) in PILOTO_PARAR:
        return None
    achado = re.match(r"\W*(?:(?:entr(?:a|ar|e)|ativ(?:a|ar|e)|lig(?:a|ar|ue)|inici(?:a|ar|e))\s+"
                      r"(?:(?:em|no|o)\s+)?(?:modo\s+)?|modo\s+)pilo(?:to|tu|t)?(?!\w)[\s,.:;!\-–—]*",
                      str(comando), re.I)
    return str(comando)[achado.end():].strip() if achado else None


def objetivo_piloto(comando):
    """'piloto, abre o chrome e pesquisa gatos' → 'abre o chrome e pesquisa gatos'; None se não é piloto.

    'piloto' sozinho devolve "" (o Núcleo pergunta o objetivo); 'para o piloto' não entra aqui —
    parar é tratado por eh_piloto_parar.
    """
    texto = normalizado(comando)
    if texto in PILOTO_PARAR:
        return None
    # o objetivo sai do texto original: acentos, maiúsculas e endereços são o que será digitado
    achado = re.match(r"\W*(?:modo\s+)?piloto(?![A-Za-z0-9_])[\s,.:;!\-–—]*", str(comando), re.I)
    return str(comando)[achado.end():].strip() if achado else None


def eh_piloto_parar(comando):
    return normalizado(comando) in PILOTO_PARAR


VOZID_APRENDER = {"aprende minha voz", "aprender minha voz", "aprenda minha voz",
                  "memoriza minha voz", "memorizar minha voz", "reconhece minha voz",
                  "reconhecer minha voz", "treina minha voz", "treinar minha voz",
                  "ensina minha voz", "ensinar minha voz", "grava minha voz", "gravar minha voz"}
VOZID_ESQUECER = {"esquece minha voz", "esquecer minha voz", "apaga minha voz",
                  "apagar minha voz", "desaprende minha voz", "desaprender minha voz",
                  "remove minha voz", "remover minha voz", "deleta minha voz", "deletar minha voz"}


def pedido_vozid(comando):
    """'aprende minha voz' → 'aprender', 'esquece minha voz' → 'esquecer'; None se não é sobre Voice ID."""
    texto = normalizado(comando)
    if texto in VOZID_APRENDER:
        return "aprender"
    if texto in VOZID_ESQUECER:
        return "esquecer"
    return None


VERBOS_DE_ACAO = {"faz", "faca", "abre", "abra", "fecha", "feche", "liga", "ligue", "desliga", "desligue", "tira",
                  "tire", "toca", "toque", "pausa", "pause", "pula", "pule", "cria", "crie", "envia", "envie",
                  "manda", "mande", "mostra", "mostre", "salva", "salve", "apaga", "apague", "muda", "mude"}


def eh_pedido_de_acao(comando):
    """Frase que começa com verbo de ação (faz, envia, cria...) e não é pergunta: é pedido para o Núcleo fazer."""
    palavras = normalizado(comando).split()
    return bool(palavras) and palavras[0] in VERBOS_DE_ACAO and not eh_pergunta(comando)


CONSULTAS_FERRAMENTA = {"tela", "janela", "nota", "notas", "notificacao", "notificacoes", "clipboard",
                        "transferencia", "prateleira", "wallpaper", "parede", "tarefa", "tarefas",
                        "processo", "processos", "auditoria", "historico", "funcoes", "copiei", "copiado",
                        "clima", "chover", "chuva", "temperatura", "previsao", "cotacao", "dolar", "euro",
                        "noticia", "noticias", "manchetes"}


def eh_consulta_ferramenta(comando):
    """Frase que pede algo que uma ferramenta de leitura responde (tela, notas, notificações...).

    "Música" fica fora de propósito: perguntas sobre música continuam indo ao modelo de conversa.
    """
    texto = normalizado(comando)
    palavras = set(texto.split())
    return bool(palavras & CONSULTAS_FERRAMENTA)
