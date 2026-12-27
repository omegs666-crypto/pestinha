"""
CONFIG - caminhos, permissões da sessão, perfis de tempo e pets.

Tudo o que o usuário escolhe na tela inicial mora em memory/permissions.json (ver paths.py)
e é gravado a CADA mudança (se o programa cair, a escolha não se perde).
"""

import random

from .paths import pet_id_valido
from .store import read_json, read_lines, write_json

EMOTIONS = ["feliz", "contente", "observando", "curioso", "bravo", "triste", "assustado", "dramatico"]

EMOTION_NAMES = {
    "feliz": "FELIZ",
    "contente": "CONTENTE",
    "observando": "OBSERVANDO",
    "curioso": "CURIOSO",
    "bravo": "BRAVO",
    "triste": "TRISTE",
    "assustado": "ASSUSTADO",
    "dramatico": "DRAMÁTICO",
    "dormindo": "DORMINDO",
}

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}

OLLAMA_HOST = "http://127.0.0.1:11434"   # servidor local do Ollama (só loopback)

PANIC_HOTKEY_TEXT = "Ctrl + Alt + Shift + B"

# ============================================================
# PERMISSÕES
# ============================================================

DEFAULT_PERMISSIONS = {
    "ativo": True,             # False depois do pânico, até religar na tela inicial
    "configurado": False,      # True depois de clicar em Começar: as próximas aberturas pulam a tela
    "pet": "bryan",
    "travessuras": False,      # interruptor mestre de memes/fotos/bilhetes
    "memes": True,
    "fotos": False,
    "bilhetes": True,
    "cutucar": True,
    "carinho": True,           # esfregar o mouse nele = carinho, e ele aprende com isso
    "arrastar": True,
    "pousar_janelas": True,
    "tela_cheia": False,       # experimental: aparecer em jogo/vídeo/apresentação
    "rotina": False,           # grava a timeline por minuto (só categorias); nada usa esses dados ainda
    "modo_teste": False,       # desligado por padrão: o modo teste é só para desenvolvimento
    "mostrar_emocao": False,   # só vale com modo_teste ligado
    "bolinha": True,           # a bolinha para ele brincar
    "fogos": True,             # fogo de artifício quando ele fica feliz de verdade (rede)
    "segundo_celebro": False,  # escreve o diário e o aprendizado dele em Markdown num vault do Obsidian
    "segundo_celebro_pasta": "",  # pasta do vault escolhida na tela inicial (vazio = não configurado)
    "pet_mente": "jorge",      # o persona que fala pela LLM (a mente); o pet do corpo é "pet"
    "mente_llm": True,         # a mente responde no chat e comenta os insights
    "ia_arquivos": True,       # o chat pode materializar arquivos gerados pela IA (~/Downloads/Pestinha)
    "voz": False,              # fala em voz alta o que ele sente (frases de pets/<pet>/falas/)
    "voz_modo": "sistema",     # "sistema" (voz do SO), "tts" (servidor TTS local) ou "llm" (LLM local)
    "voz_url": "",             # servidor local (TTS ou LLM, ex.: http://localhost:11434/api/generate)
    "llm_modelo": "",          # modelo da LLM local (ex.: "llama3"); vazio = o padrão do servidor
    "ollama_chat_modelo": "lfm3-omni",  # modelo fixo do chat (texto + voz); a ilha oferece o pull se faltar
    "provedor_llm": "glm",           # GLM gratuito, OpenRouter gratuito ou Ollama local
    "glm_api_key": "",               # chave Z.ai, guardada apenas em memory/permissions.json
    "glm_modelo": "glm-4.7-flash",   # texto/raciocínio, gratuito conforme tabela oficial Z.ai
    "glm_visao": "glm-4.6v-flash",   # visão, gratuito conforme tabela oficial Z.ai
    "openrouter_key": "",            # chave do OpenRouter; fica só em memory/permissions.json
    "openrouter_modelo": "openrouter/free",  # rota grátis; outros IDs precisam terminar em :free
    "openrouter_visao": "",          # modelo da nuvem com visão; vazio = tenta o local (qwen3-vl)
    "nvidia_key": "",                # chave do build.nvidia.com; fica só em memory/permissions.json
    "nvidia_modelo": "nvidia/nemotron-3.5-lightning-30b-a3b",  # cérebro NIM gratuito
    "whatsapp_transporte": "desktop",  # "desktop" (UIA visível) ou "web" experimental com sessão persistente
    "whatsapp_canal": False,       # recebe e responde WhatsApp via ponte Baileys local (precisa de Node.js)
    "whatsapp_chats": "",          # jids/números autorizados além do chat "Você" (vazio = só você)
    "telegram_ativo": False,       # bot do Telegram ouvindo e respondendo (token do @BotFather)
    "telegram_token": "",          # token do bot; fica só em memory/permissions.json
    "devin_cwd": "",               # pasta de trabalho do Devin; vazio = a última aberta no Devin Desktop
    "voz_conversa_continua": False,  # True: depois de responder, ouve sem precisar de "Ok Núcleo"
    "telegram_chats": "",          # ids de chat autorizados, separados por vírgula; vazio = ninguém
    "piloto": False,             # Modo Piloto: o Núcleo dirige a tela sozinho até concluir o objetivo
    "vozid": False,              # Voice ID: só a sua voz acorda o Núcleo ("aprende minha voz" grava)
    "dock_ativo": False,         # faixa de apps estilo macOS/Linux (fixados + janelas abertas)
    "dock_posicao": "rodape",    # "rodape" centralizado, "rodape-cheio" largura total, "lateral" direita
    "dock_zoom": True,           # ícones crescem sob o cursor (efeito macOS)
    "dock_widgets": True,        # hora, data e mídia na ponta da faixa
    "dock_esconder_taskbar": False,  # opt-in: esconde a taskbar do Windows enquanto o dock está ativo
    "dock_fixados": "[]",        # JSON: [{"caminho","nome"}] — apps fixados no dock
    "ilha": False,             # ilha interativa no topo da tela (estilo Coucou): espreita e expande em pills
    "ilha_web": True,          # usa a ilha em WebEngine (ui/web); False ou sem WebEngine = ilha nativa Qt
    "pet_na_tela": True,       # False: o pet sai da tela, a ilha e o resto continuam
    "lembrete_agua": False,
    "lembrete_pausa": False,
    "lembrete_olhos": False,
    "ilha_solo": False,        # um persona só: dorme na ilha até ser puxado para fora; cansado, ele volta
    "ilha_mascote": True,      # aparência da ilha: rosto do pet na barra
    "ilha_relogio": True,      # aparência da ilha: data e hora
    "ilha_midia": True,        # aparência da ilha: cartão de música (sessão de mídia do Windows)
    "ilha_ocultar_sozinha": True,  # sem uso por 5 min, a ilha vira a faixa do rodapé (passar o mouse espia)
    "ilha_estilo": "classica",  # "classica" (painel completo) ou "compacta" (abas de ícones, estilo PixelPerch)
    "letras_online": False,    # letras sincronizadas do LRCLIB (envia título/artista da faixa ao lrclib.net)
    "clipboard_historico": False,  # guarda o histórico do que você copia (só texto, na pasta memory/)
    "ilha_musica_auto": True,      # ao tocar música no Spotify, a ilha entra no modo música sozinha
    "jorge_visao": True,           # o Jorge analisa imagens anexadas no chat (modelo local com visão)
    "escuta_jorge": True,          # ouve o microfone o tempo todo e só age em frases que começam com "Ok Nucleo"
    "compacta_abas": "musica,busca,ia,calendario,notas,prateleira,wallpapers,clipboard,controles,tempo,tarefas,ferramentas,notificacoes,chat,monitor,som,painel,grade,fluxos,cerebro",
    "home_atalhos": "",            # atalhos escolhidos no Hub para a tela principal clássica
}

# (chave, rótulo, descrição) na ordem da tela inicial
PERMISSION_GROUPS = [
    ("Travessuras", [
        ("travessuras", "Travessuras", "Interruptor geral: sem ele, nada de memes, fotos ou bilhetes."),
        ("memes", "Trazer memes", "Imagens de pets/<pet>/memes/<emoção>/."),
        ("fotos", "Trazer fotos", "Imagens de assets/comum/fotos/."),
        ("bilhetes", "Deixar bilhetes", "Post-its com frases de pets/<pet>/recadinhos.txt."),
    ]),
    ("Interação", [
        ("cutucar", "Cutucar", "Clicar nele é uma cutucada, e ele reage."),
        ("carinho", "Carinho e aprendizado",
         "Passar o mouse para lá e para cá em cima dele é carinho. Ele aprende a gostar "
         "do que estava acontecendo quando ganhou carinho (e a desgostar de ser dispensado)."),
        ("arrastar", "Arrastar e arremessar", "Segurar, girar com a rodinha e jogar longe."),
        ("pousar_janelas", "Pousar em janelas", "Solto no ar, ele pode cair em cima da barra de título."),
    ]),
    ("Contexto", [
        ("tela_cheia", "Aparecer em tela cheia (experimental)",
         "Por padrão ele some em jogos, vídeos e apresentações."),
    ]),
    ("Rotina", [
        ("rotina", "Registrar minha rotina",
         "Grava 1 linha por minuto em timeline.csv, na pasta de dados: hora, categoria de atividade, "
         "trocas de programa, ocioso. Nunca títulos, sites ou conteúdo. O pet ainda não usa esse histórico."),
    ]),
    ("Brincadeira", [
        ("fogos", "Fogos de artifício", "Quando ele fica muito feliz, a alegria da rede pode soltar um fogo."),
        ("bolinha", "Bolinha", "Uma bolinha para ele brincar. Se você levar para longe, ele reage (pode ficar triste, bravo ou ir atrás)."),
    ]),
    ("Segundo cérebro", [
        ("segundo_celebro", "Segundo cérebro (Obsidian)",
         "Escreve o diário do dia e o que ele aprendeu em Markdown dentro de Pestinha/<pet>/ "
         "na pasta do seu vault. Ele só escreve, nunca lê; fica tudo no seu computador."),
    ]),
    ("Voz", [
        ("voz", "Falar em voz alta",
         "Ele comenta o que sente com frases de pets/<pet>/falas/<emoção>.txt. Usa a voz do "
         "Windows ou um servidor TTS local; nada sai para a internet."),
    ]),
    ("Ilha", [
        ("ilha", "Ilha no topo da tela",
         "Uma ilha no estilo Coucou no topo-centro: o rostinho dele espreita quando o mouse "
         "passa e abre uma visão geral com atalhos (monitor, painéis, castigo, voz)."),
        ("ilha_solo", "Um persona só (ele mora na ilha)",
         "Enquanto fica na ilha, ele dorme e recupera energia. Com energia suficiente, arraste o "
         "rostinho para acordá-lo e levá-lo à tela; quando cansar, ele volta para dormir."),
        ("ilha_mascote", "Mostrar o rosto do pet na ilha", "Desligado, a barra da ilha fica sem o rostinho dele."),
        ("ilha_relogio", "Mostrar data e hora na ilha", "Desligado, a barra da ilha mostra só o balão e o orbe."),
        ("ilha_midia", "Mostrar o cartão de música", "Desligado, o cartão de música não aparece no trilho da ilha."),
        ("ilha_ocultar_sozinha", "Ocultar a ilha sozinha",
         "Depois de 5 minutos sem usar a ilha, ela vira uma faixa discreta no rodapé da tela. Passar o mouse nela a espia. Desligado, a ilha fica como está."),
    ]),
    ("Teste", [
        ("modo_teste", "Modo teste", "Tempos curtos: travessuras e emoções acontecem em segundos."),
        ("mostrar_emocao", "Mostrar nome da emoção", "Texto pequeno embaixo dele (só no modo teste)."),
    ]),
]


def permissoes_validas(novo):
    """Mantém só as chaves conhecidas e com o mesmo tipo do padrão."""
    return {k: v for k, v in novo.items()
            if k in DEFAULT_PERMISSIONS and type(v) is type(DEFAULT_PERMISSIONS[k])}


def load_permissions(paths):
    """Lê as permissões salvas e completa as que faltam com o padrão (um arquivo antigo continua valendo)."""
    perms = dict(DEFAULT_PERMISSIONS)
    saved = read_json(paths.permissions, default=None)
    if isinstance(saved, dict):
        perms.update(permissoes_validas(saved))
    return perms


def save_permissions(paths, perms):
    """Grava as permissões em memory/permissions.json."""
    write_json(paths.permissions, perms, indent=1)


# ============================================================
# PERFIS DE TEMPO (segundos)
# ============================================================

PROFILES = {
    "teste": {
        "mischief_interval": (20.0, 45.0),
        "max_objects": 3,
        "emotion_tau": 1.5,          # quão rápido a emoção segue o cérebro
        "emotion_dwell": 0.6,        # tempo mínimo numa emoção
        "roam_interval": (2.0, 5.0),
        "drama_window": 15.0,
        "drama_count": 3,
        "away_after": 10.0,
        "righting_after": 3.0,       # tempo tombado antes de tentar levantar
        "learn_rate": 0.004,         # ~5 s de carinho já mudam uma associação
        "cond_rate": 0.12,           # condicionamento: ~10 repetições já criam a antecipação
        # homeostase (s): quanto dura cada reserva
        "energy_span": 300.0,        # acordado e parado, de cheio a vazio
        "sleep_recover": 60.0,       # dormindo, de vazio a cheio
        "stim_decay": 40.0,          # estimulação some sem nada acontecer
        "contact_span": 120.0,       # de satisfeito a carente sem interação
        # memória episódica
        "episode_ok": 45.0,          # objeto que fica isso na tela = aceito
        "episode_window": 15.0,      # janela para ver se a ação teve efeito
        "dismiss_patience": 30.0,    # fechar depois disso já não é tão ruim
        "explore": 0.25,             # chance de testar uma ação qualquer
        # protesto: raiva sustentada vira insatisfação
        "grievance_up": 45.0,        # raiva média de 0,4 chega à revolução em ~3,5 min
        "grievance_down": 420.0,     # ignorado, a insatisfação some em ~7 min
        "stage_up": [0.12, 0.4, 0.68, 1.0],  # reclamação, manifestação, greve, revolução
        "stage_dwell": 20.0,         # s mínimos em cada estágio antes de subir (teste)
        "sad_up": 30.0,              # tristeza: ~30 s de tristeza leva ao abandono (sozinho: ~5 min)
        "sad_down": 300.0,
        "sad_stage_up": [0.2, 0.5, 0.8, 1.0],
        "stage_hyst": 0.06,          # cartaz só some quando cai este tanto abaixo do limiar
    },
    "normal": {
        "mischief_interval": (300.0, 900.0),
        "max_objects": 3,
        "emotion_tau": 5.0,
        "emotion_dwell": 1.5,
        "roam_interval": (6.0, 15.0),
        "drama_window": 15.0,
        "drama_count": 3,
        "away_after": 60.0,
        "righting_after": 8.0,
        "learn_rate": 0.001,
        "cond_rate": 0.03,
        "energy_span": 3 * 3600.0,
        "sleep_recover": 20 * 60.0,
        "stim_decay": 240.0,
        "contact_span": 40 * 60.0,
        "episode_ok": 300.0,
        "episode_window": 30.0,
        "dismiss_patience": 60.0,
        "explore": 0.1,
        "grievance_up": 1800.0,      # ~1 h de provocação até a revolução
        "grievance_down": 3600.0,
        "stage_up": [0.25, 0.5, 0.75, 1.0],
        "stage_dwell": 120.0,        # s mínimos em cada estágio antes de subir (normal)
        "sad_up": 2400.0,            # tristeza: ~40 min sozinho ou triste leva ao abandono
        "sad_down": 5400.0,
        "sad_stage_up": [0.25, 0.5, 0.75, 1.0],
        "stage_hyst": 0.12,
    },
}


def load_programas(paths):
    """Lê assets/comum/programas.json: {categoria: [nomes de programa]}. Categoria ou nome inválido é ignorado."""
    salvo = read_json(paths.programas, default=None)
    if not isinstance(salvo, dict):
        return {}
    return {categoria: [nome for nome in nomes if isinstance(nome, str)]
            for categoria, nomes in salvo.items() if isinstance(nomes, list)}


def check_assets(conteudo):
    """Lista o que falta no conteúdo do pet (pets/<pet>/ ou assets/comum/), para avisar em vez de quebrar."""
    warnings = []
    pasta = _relativo(conteudo.proprio)
    if not conteudo.memes.exists():
        warnings.append(f"sem pasta memes/ em {pasta} nem em assets/comum/: sem memes")
    elif not any(list_images(conteudo.memes / e) for e in EMOTIONS):
        warnings.append(f"a pasta {_relativo(conteudo.memes)} está vazia: sem memes")
    if not conteudo.notes.exists():
        warnings.append(f"sem recadinhos.txt em {pasta}: sem post-its")
    if not conteudo.signs.exists():
        warnings.append(f"sem cartazes.txt em {pasta}: usando frases neutras")
    return warnings


def _relativo(caminho):
    """Caminho curto para mensagens: só as duas últimas partes da pasta, com a barra no fim."""
    return "/".join(caminho.parts[-2:]) + "/"


def profile(perms):
    """Tempos do pet para o modo escolhido: 'teste' é acelerado, 'normal' é o real."""
    return PROFILES["teste" if perms.get("modo_teste") else "normal"]


# ============================================================
# PETS
# ============================================================

APP_NOME = "Pestinha"             # o programa; cada personagem tem o próprio nome (pets/<pet>.json)
PET_PADRAO = "bryan"

DEFAULT_PET = {
    "nome": None,                       # sem nome no .json: o id com inicial maiúscula
    "seed": 7,
    "brincadeira": {"bola": 1.0, "arremesso": 0.6, "postit": 0.5},   # pesos: 0 desliga
    "temperamento": {},
    "reacao_notebook": "bravo",         # o que sente se arrancarem o notebook: "bravo" ou "triste"
}


def list_pets(paths):
    """Os personagens são os pets/<id>.json com id válido. Pasta de memória não cria personagem."""
    if not paths.pets.exists():
        return [PET_PADRAO]
    names = sorted(p.stem for p in paths.pets.glob("*.json") if pet_id_valido(p.stem))
    return names or [PET_PADRAO]


def escolher_pet(paths, pedido):
    """O pet salvo, se ainda existir; senão o padrão (ou o primeiro que houver)."""
    pets = list_pets(paths)
    if pedido in pets:
        return pedido
    return PET_PADRAO if PET_PADRAO in pets else pets[0]


def _numero_ok(valor, minimo=0.0):
    """Diz se o valor é um número finito e não negativo (ou maior que `minimo`)."""
    return (type(valor) in (int, float) and valor == valor and valor not in (float("inf"),)
            and valor >= minimo)


def _pet_valido(saved):
    """Só os campos do tipo certo entram; o resto fica com o padrão."""
    out = {}
    if isinstance(saved.get("nome"), str) and saved["nome"].strip():
        out["nome"] = saved["nome"]
    if type(saved.get("seed")) is int and saved["seed"] >= 0:
        out["seed"] = saved["seed"]
    brinc = saved.get("brincadeira")
    if isinstance(brinc, dict) and all(isinstance(k, str) and _numero_ok(v) for k, v in brinc.items()):
        out["brincadeira"] = dict(brinc)
    temp = saved.get("temperamento")
    if isinstance(temp, dict) and all(isinstance(k, str) and _numero_ok(v) for k, v in temp.items()):
        out["temperamento"] = dict(temp)
    if saved.get("reacao_notebook") in ("bravo", "triste"):
        out["reacao_notebook"] = saved["reacao_notebook"]
    if isinstance(saved.get("aparencia"), dict):
        out["aparencia"] = dict(saved["aparencia"])    # cores e acessórios: validados em body/desenho_rosto.py
    return out


def load_pet(paths, name):
    """Carrega o personagem: pets/<pet>.json sobre o padrão, com o nome e o id."""
    pet = dict(DEFAULT_PET)
    saved = read_json(paths.definicao(name), default=None)
    if isinstance(saved, dict):
        pet.update(_pet_valido(saved))
    pet["id"] = name
    if not pet["nome"]:
        pet["nome"] = name.capitalize()
    return pet


# ============================================================
# ASSETS
# ============================================================


def list_images(folder):
    """Imagens (png, jpg, gif, webp, bmp) de uma pasta; pasta inexistente vira lista vazia."""
    if not folder.exists():
        return []
    return [p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT]


def meme_for(memes_dir, emotion):
    """Meme da pasta da emoção; se vazia, de qualquer emoção da mesma pasta (do mesmo pet); se nada, None."""
    own = list_images(memes_dir / emotion)
    if own:
        return random.choice(own)
    every = [img for e in EMOTIONS for img in list_images(memes_dir / e)]
    return random.choice(every) if every else None


def random_photo(fotos_dir):
    """Uma foto ao acaso da pasta de fotos, ou None se não houver."""
    photos = list_images(fotos_dir)
    return random.choice(photos) if photos else None


class Notes:
    """Frases de recadinhos.txt (uma por linha, # é comentário). Relê se o arquivo mudar."""

    def __init__(self, path):
        """Post-its de um arquivo de texto (uma frase por linha), relidos quando o arquivo muda."""
        self.path = path
        self.mtime = None
        self.lines = []
        self.last = None

    def _reload(self):
        """Relê o arquivo só se a data de modificação mudou (assim dá para editar com o pet aberto)."""
        try:
            mtime = self.path.stat().st_mtime
        except OSError:
            self.lines = []
            return
        if mtime == self.mtime:
            return
        self.mtime = mtime
        self.lines = [
            line.strip() for line in read_lines(self.path)
            if line.strip() and not line.lstrip().startswith("#")
        ]

    def has_lines(self):
        """Diz se há algum post-it disponível."""
        self._reload()
        return bool(self.lines)

    def pick(self):
        """Um post-it ao acaso, sem repetir o último quando há outros."""
        self._reload()
        if not self.lines:
            return None
        options = [l for l in self.lines if l != self.last] or self.lines
        self.last = random.choice(options)
        return self.last
