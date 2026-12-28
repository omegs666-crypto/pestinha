"""
APP - a composição: liga os sentidos, o cérebro, o corpo e os controladores.

Relógios (todos na thread do Qt):
    16 ms   física, comportamento, travessuras e desenho
    100 ms  homeostase, cérebro, emoção, protesto, sono e aprendizado
    250 ms  janelas onde ele pode pousar
    500 ms  sensores do sistema (janela ativa, ocioso, tela cheia)
    30 s    salva cérebro, homeostase, memória e protesto

Este arquivo cria tudo e roda os três ciclos. O resto mora em mixins:
    controle/sessao.py      permissões, visibilidade, pausa, pânico, salvar, sair, apagar dados
    controle/interacao.py   cutucar, arrastar, arremessar, menus e notebook

Quem faz o quê:
    sense / think / frame   leitura, decisão e desenho, nessa ordem
    SleepController         dormir e acordar
    ProtestController       estágios e cartazes
    MischiefController      quando e como apronta; o que a dispensa causa
    FloatManager            painéis de teste
    SettingsStore           permissões e pânico
    PetState                o que ele sente e mostra (lido pela janela e pelo comportamento)
"""

import math
import threading
import time
from datetime import datetime

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QSystemTrayIcon

from .lag_watchdog import LagWatchdog
from . import config
from . import log as log_module
from . import migracao
from . import plataforma
from .store import pasta_gravavel
from .ajustes import (
    ATIVIDADE_MINIMA_VOO as REFLEX_MIN_HZ,
    BATIDA_FORTE as HARD_IMPACT,
    BATIDA_TONTA as DIZZY_IMPACT,
    DURACAO_TONTURA as DIZZY_SECONDS,
    INTERVALO_BATIDA as IMPACT_COOLDOWN,
    LIMIAR_CANTO_HZ,
    PUNICAO_DISPENSA as DISMISS_PENALTY,
    RECOMPENSA_CARINHO as CARESS_REWARD,
    SILENCIO_MOUSE as MOUSE_QUIET,
)
from .body.behavior import Behavior
from .body.bolinha import Ball, load_sprite
from .body.brincadeira import Play
from .body.desenho_rosto import aparencia_de
from .body.pet import PetWindow, cursor_pos
from .body.pet_state import PetState
from .body.toy import ToyTracker, bounce_off, push_from_cursor
from .controle.interacao import InteracaoMixin
from .automacao import midia, sistema
from .automacao.apps import Apps
from .automacao.catalogo import criar_automacao
from .controle.sessao import SessaoMixin
from .core.conditioning import Conditioning
from .core.emotion import PRIORITY, EmotionState
from .core.episodic import EpisodicMemory
from .core import impulsos
from .core.homeostasis import Drives
from .core.nervous_system import LIFBrain
from .core.protesto import STAGE_NAMES, Protesto
from .log import log
from .mathutil import clamp
from .mind.castigo_ctl import CastigoController
from .mind.convivencia import BALAO_INTERVALO_S, EVENTOS, Convivencia
from .mind.festa import FestaController
from .mind.mesa import MesaController, pull
from .mind.mischief_ctl import MischiefController
from .mind.protest_ctl import ProtestController
from .mind.revolucao import RevolucaoController
from .mind.segundo_cerebro import SegundoCerebro
from .mind.sleep import SleepController
from .mind.voz import Voz
from .paths import Paths
from .grafos.persona import criar_persona
from .sense import senses
from .sense.timeline import TimelineRecorder
from .ui.float_manager import FloatManager
from .ui.web_island import criar_ilha
from .ui.ui import PanicHotkey, SearchHotkey, Tray
from .world.mischief import MischiefEngine

MAX_DT = 2.0          # s: um atraso maior que isso (suspensão) não vira tempo de rede

SAVE_EVERY_MS = 30_000

# modo um-persona-só (ele mora na ilha): fora de casa a energia gasta Nx mais rápido;
# abaixo de SOLO_CANSADO ele volta voando; só recusa sair se estiver esgotado (< SOLO_PRONTO);
# descansando, recarrega de 0 a 100% em ~SOLO_RECARGA_S
SOLO_GASTO = 6.0
SOLO_CANSADO = 0.15
SOLO_PRONTO = 0.10
SOLO_RECARGA_S = 75.0


class PestinhaApp(SessaoMixin, InteracaoMixin, QObject):
    """Aplicativo do pet: junta a rede neural, os sentidos, o corpo, as travessuras e a interface. Um único objeto, criado em main.py."""
    def __init__(self, store, paths=None):
        """Monta tudo na ordem certa: primeiro a memória e o conteúdo do pet, depois a rede, os sentidos, o corpo, a bandeja e os relógios."""
        super().__init__()
        self.store = store
        self.perms = store.perms
        self.paths = paths or Paths()
        log_module.setup(self.paths.log)
        self.prof = config.profile(self.perms)
        self.debugging = lambda: self.perms["modo_teste"]

        # ----- qual pet, e onde fica a memória dele -----
        pet_id = config.escolher_pet(self.paths, self.perms["pet"])     # só um pets/<id>.json vira personagem
        migracao_feita = migracao.migrar(self.paths, pet_id)
        if migracao_feita.pet_ok(pet_id):
            self.pet_paths = self.paths.pet(pet_id)
            self.aviso_migracao = None
        else:
            # pendência na migração: usa os arquivos antigos, como antes, e avisa (nada é perdido)
            self.pet_paths = self.paths.pet_legado(pet_id)
            self.aviso_migracao = ("A memória ainda está no formato antigo (migração pendente: "
                                   f"{migracao_feita.resumo()}). Nada foi apagado; veja memory/logs.")
            log(f"[migração] {pet_id} em modo compatível: {migracao_feita.resumo()}")

        # ----- cérebro e estado interno -----
        pet_def = config.load_pet(self.paths, pet_id)
        self.conteudo = self.paths.conteudo(pet_id)   # frases, cartazes e imagens deste pet
        self.nome = pet_def["nome"]                   # quem fala nos textos; o programa é config.APP_NOME
        self.reacao_notebook = pet_def["reacao_notebook"]     # "bravo" ou "triste": depende do pet
        self.brain = LIFBrain(seed=pet_def["seed"], temperament=pet_def.get("temperamento"))
        self.state_file = self.pet_paths.nervous
        self.brain.load(str(self.state_file))
        self.mente = self._carregar_mente()       # a outra persona: quem fala pela LLM (o Núcleo)
        self.intensities = {}       # última entrada da rede (para o monitor)
        self.impulsos = {}          # impulsos forçados pelo monitor: canal -> (intensidade, até quando)
        self.registro_impulsos = []  # últimos impulsos enviados, para o painel de reações
        self.pulso_recusa = 0.0     # 1 quando ele recusou um pedido (vira RECUSA na rede)
        self.drives = Drives()
        self.drives.load(self.pet_paths.drives, self.prof)
        self.memory = EpisodicMemory(self.pet_paths.episodes, self.pet_paths.preferences)
        self.memory.load()
        self.emotion = EmotionState()
        self.pet_state = PetState()
        self.conditioning = Conditioning(self.pet_paths.conditioning, self.prof["cond_rate"])
        self.conditioning.load()
        self.prev_pet_dist = None
        self.protest = Protesto(self.conteudo.signs, self.pet_paths.protest)
        self.protest.load(self.prof)

        # ----- sentidos -----
        senses.definir_programas(config.load_programas(self.paths))
        self.senses = senses.ComputerSenses()
        self.tracker = senses.ActivityTracker()
        self.activity = "IDLE"
        self.idle_seconds = 0.0
        self.fullscreen = False
        self.platforms = []
        self.keyboard_active = False
        self.last_cursor = (0, 0)
        self.mouse_moved_at = 0.0
        self.timeline = TimelineRecorder(self.paths.timeline, lambda: self.perms["rotina"])

        # ----- corpo e travessuras -----
        left, top, right, _bottom = self.bounds()
        self.pet = PetWindow(right - 220, top + 120, self.pet_state)
        self.pet.aparencia = aparencia_de(pet_def.get("aparencia"))
        self.pet.poked.connect(self.on_poke)
        self.pet.double_clicked.connect(self.on_double_click)
        self.pet.drag_started.connect(self.on_drag_started)
        self.pet.drag_ended.connect(lambda: self.senses.set_dragging(False))
        self.pet.thrown.connect(self.on_thrown)
        self.pet.menu_requested.connect(self.show_pet_menu)
        self.ball_stored = False    # você guardou a bolinha pelo menu
        self.mischief = MischiefEngine(self.conteudo)
        self.mischief.dismissed.connect(self.on_dismissed)
        self.behavior = Behavior(self.pet.body, self.pet_state, self.mischief)

        # ----- controladores -----
        self.sleep = SleepController(self.emotion, self.drives, self.memory, self.debugging)
        self.protest_ctl = ProtestController(self.protest, self.pet.body, self.behavior,
                                             self.senses, self.drives, self.pet_state, self.debugging)
        self.sad = Protesto(self.conteudo.signs, self.pet_paths.sad_protest, kind="tristeza")
        self.sad.load(self.prof)
        self.sad_ctl = ProtestController(self.sad, self.pet.body, self.behavior,
                                         self.senses, self.drives, self.pet_state, self.debugging)
        self.ball = Ball(left + 400, self.bounds()[3] - 40, sprite=load_sprite(self.conteudo.bolinha_tenis))
        self.play_weights = pet_def.get("brincadeira", None)
        self.behavior.ball = self.ball
        self.behavior.play = Play(self.play_weights)
        self.toy_tracker = ToyTracker()
        self.cursor_vel = (0.0, 0.0)
        self._prev_cursor = None
        self._prev_cursor_t = 0.0
        self.last_cursor_push = -1e9
        self.mischief_ctl = MischiefController(self.mischief, self.memory, self.drives, self.senses,
                                               self.behavior, self.emotion, self.debugging)
        self.floats = FloatManager(self)
        self.mischief_ctl.postit_weight = Play(self.play_weights).weight("postit")
        self.festa = FestaController(self.debugging)
        self.mesa = MesaController(self.debugging, self)
        self.castigo = CastigoController(self, self.debugging)
        paper = load_sprite(self.conteudo.bolinha_papel)
        self.revolucao = RevolucaoController(self.behavior.play, self.debugging, sprite=paper)

        # ----- segundo cérebro (Obsidian): diário e aprendizado em Markdown -----
        self.cerebro2 = SegundoCerebro(self.perms, pet_id, self.nome)
        self.convivencia = Convivencia(self.pet_paths.convivencia)      # o que ele lembra de você
        self.convivencia.load()
        self.persona = criar_persona(self.pet_paths.persona, self.pet_paths.reacoes, self._executar_acao_persona,
                                     self._adiar, self._contexto_persona)       # reações do pet (aba Persona)
        self.persona.carregar()
        self.automacao_apps = Apps(self.paths.automacoes_apps)
        self.automacao_apps.carregar()
        self.automacao = criar_automacao(self.paths.automacoes_grafo, self._executar_acao_automacao,
                                         self._adiar, self._contexto_automacao)   # automações (aba Automações)
        self.automacao.carregar()
        self.grafos = {"persona": self.persona, "automacao": self.automacao}
        self._iniciar_gatilhos_automacao()
        self.ultimo_balao = -1e9
        self.voz = Voz(self.perms, self.conteudo, self.debugging, pesos=self.convivencia.peso)
        self._c2 = {"carinho": False, "preso": False, "sentado": False,
                    "dormindo": False, "fugas": self.castigo.vitorias["fugir"],
                    "emocao": None}
        self.ilha = criar_ilha(self)                # ilha no topo: WebEngine (Coucou) ou nativa como fallback
        getattr(self.ilha, "tocar_abertura", lambda: None)()
        self.lag_watchdog = LagWatchdog()           # registra no log o que trava a interface (ver [lag])
        self.lag_watchdog.iniciar()
        self.dock = None                            # faixa de apps (H) — criada quando dock_ativo liga
        self._sincronizar_dock()
        self.busca_hotkey = None
        abrir_busca = getattr(self.ilha, "abrir_busca", None)
        if callable(abrir_busca):
            self.busca_hotkey = SearchHotkey()
            self.busca_hotkey.pressed.connect(abrir_busca)

        # ----- modo um-persona-só: ele mora na ilha e sai quando você arrasta -----
        self._solo_livre = False    # False = descansando na ilha (só o mascote aparece)
        self._voltando = False      # voando de volta para a ilha (cansado ou o modo ligou)
        self._segurando_solo = False  # recém-tirado da ilha: preso no cursor até você soltar

        # ----- reflexos e medições -----
        self.in_flight = False      # voando depois de um arremesso
        self.last_impact = 0.0
        self.last_poke = 0.0
        self.poke_probe = None      # (quando medir, CHEER antes da cutucada)
        self.last_poke_response = None

        # ----- interface -----
        self.settings = None
        self.tray = Tray(self.nome)
        self.tray.open_settings.connect(self.open_settings)
        self.tray.open_monitor.connect(lambda: self.floats.open("neural"))
        self.tray.open_panel.connect(lambda: self.floats.open("greve"))
        self.tray.toggle_floating.connect(self.toggle_floating)
        self.tray.toggle_pause.connect(self.toggle_pause)
        self.tray.toggle_hidden.connect(self.toggle_hidden)
        self.tray.clear_things.connect(self.clear_things)
        self.tray.panic.connect(self.panic)
        self.tray.quit.connect(self.quit)
        self.hotkey = PanicHotkey()
        self.hotkey.pressed.connect(self.panic)
        self.wiping = False         # True depois de "apagar tudo": não grava mais nada ao sair
        self.paused = False
        self._pausado_em = None         # quando a pausa começou (para descontar do tempo dos episódios)
        self._ultimo_think = None       # quando a rede foi integrada pela última vez
        self.hidden = False

        # ----- relógios -----
        self.last_frame = time.monotonic()
        self._timer(16, self.frame)
        self._timer(100, self.think)
        self._timer(250, self.scan_windows)
        self._timer(500, self.sense)
        self._timer(SAVE_EVERY_MS, self.save)

        self._apply_settings()
        self.sense()
        self.scan_windows()
        problems = config.check_assets(self.conteudo)
        for text in problems:
            log(f"[assets] {text}")
        if self.aviso_migracao:
            problems.append(self.aviso_migracao)
        if not pasta_gravavel(self.paths.memory):
            problems.append(f"sem permissão para gravar em {self.paths.memory}: o que ele aprender será perdido ao fechar")
        if not self.hotkey.ok:
            problems.append(f"atalho de pânico {config.PANIC_HOTKEY_TEXT} já está em uso por outro programa")
        if self.busca_hotkey is not None and not self.busca_hotkey.ok:
            problems.append("Alt+Espaço não foi registrado; outro atalho pode estar usando essa combinação")
        if problems:
            self.tray.icon.showMessage(config.APP_NOME,"\n".join(problems), QSystemTrayIcon.Warning, 6000)
        if self.perms["ativo"]:
            self.tray.icon.showMessage(
                self.nome, f"Estou aqui. Pânico: {config.PANIC_HOTKEY_TEXT}",
                QSystemTrayIcon.Information, 3000,
            )

    def _timer(self, ms, slot):
        """Cria um relógio que chama `slot` a cada `ms` milissegundos."""
        timer = QTimer(self)
        timer.timeout.connect(slot)
        timer.start(ms)
        return timer

    @property
    def asleep(self):
        """Diz se o pet está dormindo."""
        return self.sleep.asleep

    # ---------------- geometria ----------------

    def screen_bounds(self):
        """Áreas úteis de todos os monitores, em coordenadas lógicas globais do Qt."""
        return [(g.x(), g.y(), g.x() + g.width(), g.y() + g.height())
                for g in (screen.availableGeometry() for screen in QGuiApplication.screens())]

    def screen_geometries(self):
        """Geometria física das telas, na mesma ordem de screen_bounds()."""
        return [(g.x(), g.y(), g.x() + g.width(), g.y() + g.height())
                for g in (screen.geometry() for screen in QGuiApplication.screens())]

    def _bounds_at(self, areas, x, y):
        """Área útil do monitor que contém o ponto, inclusive sobre barras reservadas pelo sistema."""
        if x is not None:
            encontrada = next((a for a in areas if a[0] <= x < a[2] and a[1] <= y < a[3]), None)
            if encontrada is not None:
                return encontrada
            for area, geometria in zip(areas, self.screen_geometries()):
                if geometria[0] <= x < geometria[2] and geometria[1] <= y < geometria[3]:
                    return area
        g = QGuiApplication.primaryScreen().availableGeometry()
        return g.x(), g.y(), g.x() + g.width(), g.y() + g.height()

    def bounds(self):
        """Área útil do monitor onde está o pet; usa a tela principal antes de ele ser criado."""
        if hasattr(self, "pet"):
            return self._bounds_at(self.screen_bounds(), self.pet.body.x, self.pet.body.y)
        g = QGuiApplication.primaryScreen().availableGeometry()
        return g.x(), g.y(), g.x() + g.width(), g.y() + g.height()

    def _telas(self):
        """Telas para converter pixels físicos: [(x, y, largura, altura, dpr)], a principal primeiro."""
        principal = QGuiApplication.primaryScreen()
        # só o Windows entrega pixels físicos e conserva o canto de cada tela no Qt (ver nativo_para_logico)
        outras = [s for s in QGuiApplication.screens() if s != principal] if plataforma.NOME_DO_SISTEMA == "Windows" else []
        return [(s.geometry().x(), s.geometry().y(), s.geometry().width(), s.geometry().height(), s.devicePixelRatio())
                for s in [principal, *outras]]

    def scan_windows(self):
        """Barras de título onde ele pode pousar, em todos os monitores, em coordenadas lógicas do Qt."""
        if not self.perms["pousar_janelas"] or not self.pet.isVisible():
            self.platforms = []
            return
        telas = self._telas()
        exclude = {int(self.pet.winId())} | {int(t.winId()) for t in self.mischief.things}
        exclude |= self.floats.visible_handles()
        exclude |= {int(w.winId()) for w in self.revolucao.janelas()}
        exclude |= {int(w.winId()) for w in self.protest_ctl.sign_windows()}
        exclude |= {int(w.winId()) for w in self.sad_ctl.sign_windows()}
        if self.ball.isVisible():
            exclude.add(int(self.ball.winId()))
        above = []
        platforms = []
        for hwnd, (l, t, r, b), maximized in senses.list_windows(exclude, telas[0][4]):
            tela = senses.tela_nativa((l + r) / 2, (t + b) / 2, telas)
            if tela is None:
                continue
            l, t = senses.nativo_para_logico(l, t, tela)
            r, b = senses.nativo_para_logico(r, b, tela)
            mid = (l + r) / 2
            covered = any(al <= mid <= ar and at <= t + 2 <= ab for al, at, ar, ab in above)
            above.append((l, t, r, b))
            if maximized or covered:
                continue
            if not tela[1] + 40 <= t <= tela[1] + tela[3] - 101:
                continue
            platforms.append((hwnd, l + 10, r - 10, t))
        self.platforms = platforms

    # ---------------- relógios ----------------

    def sense(self):
        """Leitura de 500 em 500 ms: programa em primeiro plano, ocioso, janelas e tela cheia."""
        if self._congelado():
            return
        self.idle_seconds = senses.get_idle_seconds()
        app = senses.get_active_app()
        self.activity = senses.detect_activity(app, self.idle_seconds, self.prof["away_after"])
        events = self.tracker.observe(app, self.activity)
        self.senses.on_events(events)
        for event in events:
            if event == "APP_CHANGED":
                self.drives.stimulate("app")
            elif event in ("ACTIVITY_CHANGED", "USER_RETURNED"):
                self.drives.stimulate("novelty")
        if self.perms["rotina"]:
            self.timeline.observe(
                self.activity, self.idle_seconds, events, self.tracker.session_seconds, self.keyboard_active
            )
        if "APP_CHANGED" in events:
            telas = self._telas()
            rect = senses.foreground_rect(telas[0][4])
            if rect:
                x, y = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
                tela = senses.tela_nativa(x, y, telas)
                if tela:
                    self.behavior.look_at(*senses.nativo_para_logico(x, y, tela), time.monotonic())
        fullscreen = senses.is_fullscreen()
        if fullscreen != self.fullscreen:
            self.fullscreen = fullscreen
            self.update_visibility()

    def think(self):
        """Passo da rede (100 ms): recebe os sentidos, decide o motor vencedor e aplica no comportamento."""
        if self._congelado():
            return
        now = time.monotonic()
        dt = min(MAX_DT, max(0.0, now - self._ultimo_think)) if self._ultimo_think is not None else 0.1
        self._ultimo_think = now
        st = self.pet_state
        body = self.pet.body
        caressing = self.perms["carinho"] and self.pet.isVisible() and st.caressing(now)

        # teclado x mouse: o sistema só dá "último input"; separamos olhando se o cursor andou
        idle = senses.get_idle_seconds()
        cursor = cursor_pos()
        if abs(cursor[0] - self.last_cursor[0]) + abs(cursor[1] - self.last_cursor[1]) > 2:
            self.mouse_moved_at = now
        self.last_cursor = cursor
        mouse_moving = now - self.mouse_moved_at < MOUSE_QUIET
        self.keyboard_active = idle < 0.3 and not mouse_moving and not caressing

        moving = min(1.0, abs(body.vx) / 200.0 + (0.0 if body.grounded else 1.0))
        # descansando na ilha no modo solo, a energia recupera como se fosse sono leve
        descansando = self._ilha_solo_ativa() and not self._solo_livre
        self.drives.update(dt, self.prof, self.asleep or descansando, moving, self.emotion.arousal,
                           self.activity == "AWAY", engaged=self.activity in ("PROGRAMMING", "DESIGNING"),
                           preso=self.castigo.dentro, visitado=self.castigo.visita > 0.5)
        self._solo_tick(now, dt)
        self.castigo.tick_lento(dt)
        if caressing:
            self.drives.stimulate("caress", dt)
            self.drives.touched("caress", dt)
            self.memory.on_interaction()
        if caressing != self._c2["carinho"]:
            self._c2["carinho"] = caressing
            self.cerebro2.registrar("começou a receber carinho" if caressing else "o carinho parou")
            if caressing:
                self._reagiu(now)

        intensities = self.senses.update(self.activity, idle, self.drives.channels(), caressing, mouse_moving)
        # condicionamento: o cursor vindo rápido para ele, ou o botão apertado em cima, antecipam
        dist = math.hypot(cursor[0] - body.x, cursor[1] - body.y)
        approaching = (self.prev_pet_dist is not None and dist < 220
                       and dt > 0 and (self.prev_pet_dist - dist) / dt > 500)
        self.prev_pet_dist = dist
        self.conditioning.set_cue("PRESS", st.pressing, now)
        self.conditioning.set_cue("APPROACH", approaching, now)
        self.conditioning.set_cue("PLACA", self.castigo.perto_da_placa(body), now)
        self.conditioning.tick(now)
        intensities["ANTICIPATE"] = self.conditioning.strength()                     # cutucada, arraste
        intensities["ANTECIPA_PLACA"] = self.conditioning.strength(cues=("PLACA",))  # ir para o canto
        # bolinha: perto dele brinca; se você levou para longe, ele sente
        ball_xy = (self.ball.body.x, self.ball.body.y)
        taken, near = self.toy_tracker.update(ball_xy, (body.x, body.y), self.ball.handled_by_user(now))
        if taken and self.perms["bolinha"] and not self.ball_stored:
            self.senses.kick("TOY_TAKEN", 0.9)
        intensities["TOY_NEAR"] = near if self.perms["bolinha"] and not self.ball_stored else 0.0
        # sinais de estado: o pedido seu, o cantinho, a memória de fugas e a recusa
        intensities["PEDIDO"] = self.mesa.intensidade_pedido(now)
        intensities.update(self.castigo.sinais(body))  # preso, memória de fuga, placa, visita, receio, rancor
        intensities["RECUSA"] = self.pulso_recusa
        self.pulso_recusa = 0.0
        intensities, self.impulsos = impulsos.aplicar(intensities, self.impulsos, now)
        total_ms = max(1, round(dt * 1000))
        while total_ms > 0:
            chunk = min(100, total_ms)
            self.brain.stimulate(intensities)
            self.brain.step(chunk)
            total_ms -= chunk
        self.intensities = intensities
        motor = self.brain.motor_activity()
        st.tone.update(motor, dt)

        change = self.protest_ctl.tick(dt, st.tone, self.prof, caressing, now)
        if change:
            self.protest_ctl.on_stage(*change)
            self.cerebro2.registrar(f"protesto: {STAGE_NAMES[change[0]]} → {STAGE_NAMES[change[1]]}")
        sad_change = self.sad_ctl.tick(dt, st.tone, self.prof, caressing, now,
                                       self.drives.channels()["LONELY"])
        if sad_change:
            self.sad_ctl.on_stage(*sad_change)
            self.cerebro2.registrar(f"tristeza: estágio {sad_change[0]} → {sad_change[1]}")
        if self.asleep:
            st.protest_stage = 0
        elif self.protest.stage:
            st.protest_stage = self.protest.stage
        else:
            st.protest_stage = 3 if self.sad.stage >= 2 else 0     # abandonado: fica sentado, quieto
        if self.poke_probe and now >= self.poke_probe[0]:
            self.poke_reflex(motor["CHEER"] - self.poke_probe[1])

        reward = 0.0
        if self.perms["carinho"] and not self.protest.stage:     # em protesto, carinho acalma mas não ensina
            if caressing:
                reward += CARESS_REWARD
            if self.mischief_ctl.penalty_active(now):
                reward += DISMISS_PENALTY
        reward += self.castigo.punicao(now)          # ser preso é recompensa negativa: o castigo ensina
        self.brain.learn(reward, dt, self.prof["learn_rate"])

        if self.in_flight:
            if body.grounded:
                self.in_flight = False
            else:
                # reflexo no ar: o que estiver mais ativo na rede agora decide a cara
                rates = self.brain.pool_rates()
                reflex, hz = max(
                    (("feliz", rates["PLAYFUL"]), ("assustado", rates["ALERT"]), ("bravo", rates["FRUSTRATION"])),
                    key=lambda item: item[1],
                )
                if hz < REFLEX_MIN_HZ:
                    reflex = "feliz"        # rede ainda quieta: voar é divertido
                self.emotion.force(reflex, 0.3, now, PRIORITY["voo"])
        if caressing:
            self.emotion.force("contente", 0.5, now, PRIORITY["carinho"])     # fecha os olhinhos na hora
            self.timeline.note_interaction(dt)

        self.sleep.tick(now, body, self.in_flight, self.protest.stage, self.behavior.mission,
                        stay_asleep=descansando)

        emotion = self.emotion.update(motor, dt, self.prof)
        if self.protest.stage >= 2 and not self.asleep:
            self.emotion.force("bravo", 0.3, now, PRIORITY["protesto"])     # cara de raiva na manifestação
            emotion = self.emotion.update(motor, 0.0, self.prof)
        elif self.sad.stage >= 2 and not self.asleep:
            self.emotion.force("triste", 0.3, now, PRIORITY["protesto"])    # abandonado: cara triste
            emotion = self.emotion.update(motor, 0.0, self.prof)
        self.timeline.note_emotion(emotion, dt)
        self.festa.tick(now, motor, emotion, self.pet.body, self._pode_soltar_fogo(), dt)
        self._atualizar_mesa(now)
        self.memory.tick(now, self.prof["episode_ok"], self.prof["episode_window"])
        self.convivencia.expirar(now)
        st.emotion = emotion
        self.behavior.on_emotion(emotion, time.monotonic())
        if emotion != self._c2["emocao"]:
            self._c2["emocao"] = emotion
            self._evento(emotion)                      # fala a emoção nova (balão e, se ligada, em voz)
            ponte = getattr(getattr(self, "ilha", None), "ponte", None)
            if ponte is not None:
                ponte.emocao.emit(emotion)             # o mascote troca de cara/gestos na hora, sem esperar o snapshot
        st.boca.passo(self.voz._falando)   # a boca fica no ritmo de sempre (10 Hz) -
        # os BRAÇOS não: eles avançam em frame(), a 60 fps, junto do desenho
        self._segundo_cerebro_estados()

    def frame(self):
        """Um quadro da tela: move o corpo pela física e atualiza a animação do pet."""
        now = time.monotonic()
        dt = min(0.05, max(0.0, now - self.last_frame))
        self.last_frame = now
        if not self.pet.isVisible() or self.paused or self.wiping:
            return

        areas = self.screen_bounds()
        monitores = self.screen_geometries()
        bounds = self.bounds()
        cursor = cursor_pos()
        body = self.pet.body
        body.step(dt, bounds, self.platforms, areas, monitores)
        self.behavior.screen_areas = areas
        if not body.held and self.mesa.pin(body, now) == "arrancado":
            self.arrancar_notebook(now)
        speed = max(body.pop_impacts(), default=0.0)
        if speed >= HARD_IMPACT and now - self.last_impact >= IMPACT_COOLDOWN:
            self.last_impact = now
            self.senses.impact(min(1.0, 0.3 + (speed - HARD_IMPACT) / 1500.0))
            if self.asleep:
                self.sleep.wake(startled=True)
            if speed >= DIZZY_IMPACT:
                self.pet_state.dizzy_until = now + DIZZY_SECONDS
        motores = self.brain.motor_activity()
        self.behavior.canto = motores["CANTO"] >= LIMIAR_CANTO_HZ
        self.behavior.tick(dt, now, cursor, bounds, self.prof, self.platforms)
        self.castigo.act(now, body, bounds, cursor, self.pet_state, motores, asleep=self.asleep)
        preso = self.castigo.dentro                  # no cantinho, nada de greve
        if self.protest.stage == 0:
            self.sad_ctl.carry(now, self.asleep or preso)
        else:
            self.sad_ctl.drop_sign()
        self.protest_ctl.carry(now, self.asleep or preso)
        ball_bounds = self._bounds_at(areas, self.ball.body.x, self.ball.body.y)
        self.ball.step(dt, ball_bounds, areas, monitores)
        self.revolucao.tick(
            now, dt, bounds, cursor, self.cursor_vel, self.pet.body, self.pet.isVisible(),
            revoltado=self.protest.stage == 4 and not self.asleep and not preso and self.pet.isVisible(),
            papel_hz=motores["PAPEL"],
            obstaculos=self._obstaculos_da_mesa(),
        )
        # o cursor também bate na bolinha
        if self._prev_cursor is not None and now > self._prev_cursor_t:
            k = now - self._prev_cursor_t
            self.cursor_vel = ((cursor[0] - self._prev_cursor[0]) / k, (cursor[1] - self._prev_cursor[1]) / k)
        self._prev_cursor, self._prev_cursor_t = cursor, now
        self.last_cursor_push = push_from_cursor(self.ball, cursor, self.cursor_vel, now, self.last_cursor_push)
        bounce_off(self.ball, [(g.x(), g.y(), g.width(), g.height())
                               for g in (t.geometry() for t in self.mischief.things if not t.carried)])
        self.behavior.toy = (self.ball.body.x, self.ball.body.y) if self.ball.isVisible() else None
        self.mischief.tick(dt, bounds[3])
        if self._segurando_solo:
            # tirado da ilha ainda com o botão apertado: ele segue o cursor até o soltar
            cx, cy = cursor
            body.x, body.y = float(cx), float(cy)
            body.vx = body.vy = 0.0
            if not (QGuiApplication.mouseButtons() & Qt.MouseButton.LeftButton):
                self._segurando_solo = False        # soltou: cai onde você deixou
                body.held = False
        if self._voltando:
            # voo de volta para a ilha: kinemático, a física do corpo fica suspensa (held)
            tx = self.ilha.x() + self.ilha.width() // 2
            ty = self.ilha.y() + 60
            dx, dy = tx - body.x, ty - body.y
            dist = math.hypot(dx, dy)
            if dist < 24:
                body.held = False
                self._voltando = False
                self._solo_livre = False            # chegou: ele descansa na ilha
                ponte = getattr(self.ilha, "ponte", None)
                if ponte is not None:
                    ponte.gesto.emit("voltou")      # o mascote reaparece com um pulinho
                    ponte.solo_livre.emit(False)
                    ponte._emitir_estado()
                self.update_visibility()
            else:
                passo = min(dist, max(90.0, dist * 5.0) * dt)   # rápido longe, macio na chegada
                body.x += dx / dist * passo
                body.y += dy / dist * passo
                body.vx = body.vy = 0.0
        st = self.pet_state
        st.bracos.passo(self.voz._falando, st.boca.abertura.valor, st.emotion)   # braços a 60 fps; a boca segue no think
        self.pet.animate(now)
        self.maybe_mischief(now, dt, bounds, cursor, motores)

    def _atualizar_mesa(self, now):
        """O neurônio SENTAR decide se ele senta no notebook. Aqui só entram as condições do corpo."""
        rates = self.brain.pool_rates()
        motores = self.brain.motor_activity()
        pode_sentar = (not self.asleep and self.pet.body.grounded and not self.pet.body.held
                       and not self.behavior.mission and not self.in_flight
                       and not self.castigo.dentro and self.castigo.fuga is None)   # preso ou fugindo não senta
        self.mesa.tick(now, rates, motores["SENTAR"], pode_sentar, self.behavior.play)
        self.pet_state.at_desk = self.mesa.sentado
        self.pet_state.desk_top = self.mesa.caderno.y() if self.mesa.sentado else None
        self.behavior.play_pull = pull(rates)
        if self.mesa.pop_recusa():                 # pediram para trabalhar e ele não quis
            self.pulso_recusa = min(1.0, 0.4 + 0.2 * self.mesa.pedidos_recentes())
            if self.debugging():
                log(f"[notebook] recusou o pedido (pedidos recentes: {self.mesa.pedidos_recentes()})")

    def _segundo_cerebro_estados(self):
        """Registra no diário do vault as bordas dos estados (preso, sentado, dormindo, fuga)."""
        for chave, atual, entrou, saiu, fala in (
            ("preso", self.castigo.dentro, "entrou no cantinho do castigo", "saiu do cantinho", "preso"),
            ("sentado", self.mesa.sentado, "sentou no notebook", "levantou do notebook", "notebook"),
            ("dormindo", self.asleep, "adormeceu", "acordou", "dormindo"),
        ):
            if atual != self._c2[chave]:
                self._c2[chave] = atual
                self.cerebro2.registrar(entrou if atual else saiu)
                if atual:
                    self._evento(fala)
        fugas = self.castigo.vitorias["fugir"]
        if fugas != self._c2["fugas"]:
            self._c2["fugas"] = fugas
            self.cerebro2.registrar(f"fugiu do cantinho (total {fugas:.0f})")
            self._evento("fuga")

    # ----- falas e reações: o pet fala no balão da ilha, com voz se ligada -----
    def falar_pet(self, texto, tom="calmo", origem="pet", voz=False, forcar=False):
        """Um balão do pet no topo da ilha (com intervalo entre falas, salvo `forcar`). Devolve se falou."""
        now = time.monotonic()
        if not texto or self.paused or self.asleep or not self.pet.isVisible():
            return False
        if not forcar and now - self.ultimo_balao < BALAO_INTERVALO_S:
            return False
        self.ultimo_balao = now
        self.ilha.anunciar(texto, tom, origem)
        self.convivencia.mostrou(texto, now)
        if voz:
            self.voz.dizer(texto, now)
        return True

    def _carregar_mente(self):
        """A mente: o persona que fala pela LLM. Aparência para o avatar, persona_mente.txt
        (fallback persona.txt) para o system prompt. Nunca quebra o app. A mente padrão usa a
        persona Jorge, mas o assistente atende por "Núcleo"."""
        mente_id = str(self.perms.get("pet_mente") or "jorge")
        try:
            mente_def = config.load_pet(self.paths, mente_id)
            pasta = self.paths.conteudo(mente_id).proprio
            persona = ""
            for arquivo in ("persona_mente.txt", "persona.txt"):
                try:
                    persona = " ".join((pasta / arquivo).read_text(encoding="utf-8").split())[:800]
                    if persona:
                        break
                except OSError:
                    continue
            nome = "Núcleo" if mente_id == "jorge" else str(mente_def.get("nome") or mente_id.capitalize())[:40]
            return {"id": mente_id, "nome": nome,
                    "aparencia": mente_def.get("aparencia") or {}, "persona": persona}
        except Exception as error:
            log(f"[mente] não carregou {mente_id}: {error}")
            return {"id": mente_id, "nome": "Núcleo", "aparencia": {}, "persona": ""}

    # ----- modo um-persona-só: ele mora na ilha; arrastado para fora, fica livre até cansar -----
    def _emitir_solo(self):
        """Avisa a ilha se o persona está fora (o mascote some) ou dentro (ele volta)."""
        ponte = getattr(getattr(self, "ilha", None), "ponte", None)
        if ponte is not None:
            ponte.solo_livre.emit(bool(self._solo_livre))

    def liberar_da_ilha(self):
        """Você puxou o mascote para fora da ilha: ele cai na tela a partir da ilha."""
        if not self._ilha_solo_ativa() or self._solo_livre:
            log(f"[solo] liberar recusado: ativo={self._ilha_solo_ativa()} livre={self._solo_livre}")
            return
        if self.drives.energy < SOLO_PRONTO:
            self.ilha.anunciar("tô esgotado… me deixa dormir um pouquinho", "calmo", "pet")
            ponte = getattr(self.ilha, "ponte", None)
            if ponte is not None:
                ponte.gesto.emit("cansado")         # o mascote dá um pulinho fraco, cansado
            log(f"[solo] liberar recusado: energia {self.drives.energy:.2f} < {SOLO_PRONTO}")
            return
        log(f"[solo] liberado da ilha (energia {self.drives.energy:.2f})")
        if self.asleep:
            self.sleep.wake(startled=False)          # tiraram ele da ilha: acorda para sair
        self._solo_livre = True
        self._segurando_solo = True                 # ele sai preso no cursor até você soltar
        body = self.pet.body
        body.x = float(self.ilha.x() + self.ilha.width() // 2)
        body.y = float(self.ilha.y() + 70)
        body.vx = body.vy = 0.0
        body.held = True
        body.grounded = False
        self.update_visibility()
        self._emitir_solo()

    def voltar_a_dormir_na_ilha(self):
        """Menu e Hub: ele volta voando para a ilha, mesmo dormindo ou com a ilha fechada."""
        self._voltar_pra_ilha("vou dormir na ilha")

    def _voltar_pra_ilha(self, fala="tô cansado… vou descansar na ilha"):
        """Cansado (ou o modo ligou com ele na tela): ele avisa e voa de volta para a ilha."""
        if self._voltando or not self._ilha_solo_ativa():
            return
        self.falar_pet(fala, tom="calmo", voz=True, forcar=True)
        self.pet.cancel_interaction()
        self._voltando = True
        body = self.pet.body
        body.held = True                    # voo roteado: a física fica suspensa até a chegada
        body.vx = body.vy = 0.0

    def _solo_tick(self, now, dt):
        """Modo um-persona-só: fora ele gasta rápido e volta cansado; dentro, recarrega depressa."""
        if not self._ilha_solo_ativa():
            return
        if self._solo_livre:
            if self._voltando:
                return
            self.drives.energy = clamp(self.drives.energy - dt * SOLO_GASTO / self.prof["energy_span"])
            if self.drives.energy < SOLO_CANSADO:
                self._voltar_pra_ilha()
        else:
            # descansando na ilha: recarga rápida (sono leve), de vazio a cheio em ~SOLO_RECARGA_S
            self.drives.energy = clamp(self.drives.energy + dt / SOLO_RECARGA_S)

    def _solo_perms(self):
        """Transições ao ligar/desligar a opção 'um persona só'."""
        if self._ilha_solo_ativa():
            if self.pet.isVisible() and not self._solo_livre:
                self._solo_livre = True       # estava na tela quando o modo ligou
            if self._solo_livre and not self._voltando:
                self._voltar_pra_ilha()       # ele volta voando para casa
        else:
            self._solo_livre = False
            self._voltando = False
            self.pet.body.held = False
        self._emitir_solo()

    def _evento(self, motivo):
        """Algo aconteceu com o pet: a reação que você configurou responde; senão, uma fala do motivo, com peso."""
        now = time.monotonic()
        if self.pet_state.bracos.reagir(motivo):                # arremesso/dispensa/preso/susto também mexem os braços
            self._gesto_ilha(motivo)                            # e o mascote repete o gesto
        if motivo in EVENTOS:
            self.convivencia.registrar(motivo, now)
        if self.persona.disparar(motivo):                       # um diagrama da Persona responde no lugar da fala padrão
            return
        tom = "alerta" if motivo in ("bravo", "assustado", "preso", "protesto") else "calmo"
        return self.falar_pet(self.voz.frase(motivo), tom, voz=True)

    def _reagiu(self, now, tipo=None):
        """Você deu atenção ao pet (cutucada, carinho): as falas recentes ganham ponto e a regra 'sim' dispara."""
        if tipo:
            self.convivencia.registrar(tipo, now)
            self.pet_state.bracos.reagir(tipo)                  # os braços reagem ao gesto, não só à emoção
        self.convivencia.reagiu(now)
        self.persona.reagiu(tipo or "atencao")                  # esperas por reação seguem o ramo 'sim'
        if tipo:
            self.persona.disparar(tipo)

    def forcar_impulso(self, canal):
        """Você força um impulso num canal do cérebro. Cutucada e carinho também disparam a reação do Persona."""
        if canal not in self.brain.sensory_names:
            return False
        agora = time.monotonic()
        self.impulsos[canal] = (impulsos.INTENSIDADE, agora + impulsos.IMPULSO_S)
        self.registro_impulsos = (self.registro_impulsos + [(time.strftime("%H:%M:%S"), canal)])[-30:]
        if canal in ("POKE", "CARESS"):
            self._reagiu(agora, "cutucada" if canal == "POKE" else "carinho")
        return True

    def _adiar(self, ms, fn):
        QTimer.singleShot(ms, fn)

    def _contexto_persona(self, evento="manual", texto=""):
        """Sinais locais que as condições da Persona podem ler."""
        return {"evento": evento, "texto": str(texto)[:2_000], "emocao": self.emotion.current}

    def _contexto_automacao(self, evento="manual", texto=""):
        """Sinais locais das Automações: evento, texto recebido (mensagem, assunto, arquivo, fala) e hora."""
        return {"evento": evento, "texto": str(texto)[:2_000], "hora": datetime.now().strftime("%H:%M")}

    def _executar_acao_persona(self, cfg, contexto):
        """Ações permitidas na Persona: falas, emoções, gestos dos braços e carinho."""
        acao, agora = cfg["acao"], time.monotonic()
        if acao in ("falar", "falar_voz"):
            if cfg["texto"]:
                self.falar_pet(cfg["texto"], cfg["tom"], voz=acao == "falar_voz", forcar=True)
        elif acao == "emocao" and not self.asleep and not self.paused:
            self.emotion.force(cfg["emocao"], cfg["segundos"], agora, priority=10)
        elif acao == "carinho":
            self.emotion.force("contente", 0.5, agora, PRIORITY["carinho"])
        elif acao == "gesto":
            self.pet_state.bracos.reagir(cfg["gesto"])
            self._gesto_ilha(cfg["gesto"])

    def _executar_acao_automacao(self, cfg, contexto):
        """Ações permitidas nas Automações: aviso, fala, música e apps que você cadastrou."""
        acao = cfg["acao"]
        if acao == "notificar":
            self.tray.icon.showMessage(cfg["titulo"], cfg["texto"], QSystemTrayIcon.Information, 5000)
        elif acao in ("falar", "falar_voz") and cfg["texto"]:
            self.falar_pet(cfg["texto"], cfg["tom"], voz=acao == "falar_voz", forcar=True)
        elif acao == "capturar_tela":
            self._salvar_print_da_tela()
        elif acao == "hub_alternar":
            self.apply_perms({cfg["funcao"]: cfg["valor"] == "true"})
        elif acao == "musica":
            midia.executar(cfg["comando"])
        elif acao in ("abrir_app", "fechar_app"):
            # Popen/taskkill congelam a UI por segundos e já mataram o canal da ilha: vão para thread
            func = self.automacao_apps.abrir if acao == "abrir_app" else self.automacao_apps.fechar
            threading.Thread(target=lambda: func(cfg["app"]), daemon=True, name="automacao-app").start()
        elif acao == "resumo_dia":
            threading.Thread(target=self._resumo_dia_falado, daemon=True, name="resumo-dia").start()
        elif acao == "volume":
            threading.Thread(target=lambda: sistema.volume(cfg.get("comando", "ver"), cfg.get("nivel") or None),
                             daemon=True, name="automacao-volume").start()
        elif acao == "brilho":
            threading.Thread(target=lambda: sistema.brilho(cfg.get("comando", "ver"), cfg.get("nivel") or None),
                             daemon=True, name="automacao-brilho").start()
        elif acao == "bloquear":
            sistema.bloquear()

    def _resumo_dia_falado(self):
        """O resumo lê arquivos e pode consultar a rede: fora da UI; a fala volta pelo canal da ponte."""
        try:
            texto = sistema.resumo_dia(self.paths.memory, self.perms.get("clima_cidade", ""))
        except Exception as erro:
            log(f"[automação] resumo do dia falhou: {erro}")
            return
        ponte = getattr(getattr(self, "ilha", None), "ponte", None)
        if ponte is not None:
            ponte.na_ui.emit(lambda: self.falar_pet(texto, "calmo", voz=bool(self.perms.get("voz")), forcar=True))
        else:
            self.falar_pet(texto, "calmo", voz=bool(self.perms.get("voz")), forcar=True)

    def _salvar_print_da_tela(self):
        """Print da tela principal salvo em Imagens/Pestinha (ação "Tirar print da tela" das Automações)."""
        from datetime import datetime
        from pathlib import Path
        from PySide6.QtGui import QGuiApplication
        try:
            tela = QGuiApplication.primaryScreen()
            pasta = Path.home() / "Pictures" / config.APP_NOME
            pasta.mkdir(parents=True, exist_ok=True)
            destino = pasta / f"print_{datetime.now():%Y%m%d_%H%M%S}.png"
            if tela is None or not tela.grabWindow(0).save(str(destino), "PNG"):
                raise RuntimeError("a captura falhou")
            log(f"[print] salvo em {destino}")
        except Exception as erro:
            log(f"[print] não consegui tirar o print: {erro}")

    def disparar_automacao(self, evento, texto=""):
        """Um evento local aconteceu (voz, pasta, horário...): as automações ativas que começam nele rodam."""
        return self.automacao.disparar(evento, self._contexto_automacao(evento, texto))

    def testar_grafo(self, tipo, evento, texto=""):
        """Teste explícito do editor: roda o gatilho escolhido mesmo com o diagrama desligado."""
        contexto = self._contexto_persona(evento, texto) if tipo == "persona" else self._contexto_automacao(evento, texto)
        return self.grafos[tipo].disparar(evento, contexto, forcar=True)

    def _iniciar_gatilhos_automacao(self):
        """Relógio (a cada minuto e a cada 5) e pasta observada: a pasta avisa só de arquivos novos."""
        self._minutos = 0
        self._pasta = self.paths.automacoes_entrada
        try:
            self._pasta.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            log(f"[automação] pasta de entrada indisponível: {error}")
        self._vistos = self._nomes_da_pasta()
        self._timer_relogio = QTimer(self)
        self._timer_relogio.setInterval(60_000)
        self._timer_relogio.timeout.connect(self._tique_relogio)
        self._timer_relogio.start()
        self._timer_pasta = QTimer(self)
        self._timer_pasta.setInterval(5_000)
        self._timer_pasta.timeout.connect(self._varrer_pasta)
        self._timer_pasta.start()

    def _tique_relogio(self):
        self._minutos += 1
        agora = datetime.now().strftime("%H:%M")
        self.disparar_automacao("horario", agora)
        if self._minutos % 5 == 0:
            self.disparar_automacao("intervalo", agora)

    def _nomes_da_pasta(self):
        try:
            return {p.name for p in self._pasta.iterdir() if p.is_file()}
        except OSError:
            return set()

    def _varrer_pasta(self):
        nomes = self._nomes_da_pasta()
        novos, self._vistos = sorted(nomes - self._vistos), nomes
        for nome in novos:
            self.disparar_automacao("pasta", nome)

    def _pode_soltar_fogo(self):
        """Diz se pode soltar fogos de artifício agora (permitido, acordado e pet visível)."""
        return self.perms["fogos"] and not self.asleep and self.pet.isVisible()

    def _obstaculos_da_mesa(self):
        """Retângulos dos post-its e objetos, onde a bolinha de papel bate."""
        return [(g.x(), g.y(), g.width(), g.height())
                for g in (t.geometry() for t in self.mischief.things if not t.carried)]

    def maybe_mischief(self, now, dt, bounds, cursor, motores):
        """Decide se vai aprontar uma travessura agora (não aprontar de castigo nem dormindo)."""
        if self.castigo.dentro:                      # de castigo não apronta (e não deixa objeto solto)
            return
        self.mischief_ctl.maybe_act(
            now, dt, bounds, cursor, self.pet.body, motores=motores,
            activity=self.activity, emotion=self.pet_state.emotion, perms=self.perms, prof=self.prof,
            fullscreen=self.fullscreen, asleep=self.asleep, protest_stage=self.protest.stage,
            working=self.activity in ("PROGRAMMING", "DESIGNING") and not self.mesa.sentado,
        )

    # ---------------- interação ----------------

    # ---------------- controles ----------------

    # ---------------- menu do botão direito ----------------
