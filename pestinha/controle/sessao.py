"""
SESSÃO - o que vale para a sessão inteira: permissões, visibilidade, pausa, pânico,
esconder, salvar, sair e apagar os dados.

Política única: pausado, desligado (pânico) ou apagando os dados, nada de rede, sentidos ou
decisões (`_congelado`). Escondido ou desligado, nada fica na tela (`update_visibility`).
Mixin de PestinhaApp: usa os atributos criados em PestinhaApp.__init__.
"""

from .. import log as log_module
from ..log import log
import time
from pathlib import Path
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon
from .. import config, store, plataforma
from ..ui.ui import SettingsDialog


class SessaoMixin:
    """Ciclo de vida da sessão: ligar e desligar, pausar, esconder, pânico, salvar e sair. Vira atributo de PestinhaApp."""
    def _congelado(self):
        """Pausado, desligado (pânico) ou apagando os dados: nada de rede, sentidos ou decisões."""
        return self.paused or not self.perms["ativo"] or self.wiping

    def apply_perms(self, new):
        """Chamado pela tela de configurações: aplica e grava na hora."""
        was_routine = self.perms["rotina"]
        self.store.update(new)
        if was_routine and not self.perms["rotina"]:
            self.timeline.close()      # grava o minuto em andamento e para
        self.prof = config.profile(self.perms)
        self.conditioning.rate = self.prof["cond_rate"]
        self._solo_perms()                              # ligar/desligar 'um persona só' move ele de lugar
        self._apply_settings()

    def _apply_settings(self):
        """Aplica as permissões atuais: o que mostrar, quais painéis e o estado do pet."""
        st = self.pet_state
        st.show_label = self.perms["modo_teste"] and self.perms["mostrar_emocao"]
        st.allow_drag = self.perms["arrastar"]
        st.allow_poke = self.perms["cutucar"]
        self._atualizar_parada()
        self.update_visibility()
        self._sincronizar_dock()

    def _sincronizar_dock(self):
        """dock_ativo cria a WebDock; desligar destrói. A taskbar só fica escondida
        enquanto dock ativo + opt-in — qualquer outra combinação restaura (idempotente)."""
        if not hasattr(self, "dock"):
            return                          # ainda em __init__, antes da ilha existir
        ativo = bool(self.perms.get("dock_ativo"))
        if ativo and self.dock is None:
            try:
                from ..ui.web_dock import WebDock
                self.dock = WebDock(self)
                self.dock.show()
                self.dock.ponte.iniciar()
            except Exception as error:
                log(f"[dock] não deu para criar: {error}")
                self.dock = None
                self.perms["dock_ativo"] = False
        elif not ativo and self.dock is not None:
            try:
                self.dock.shutdown()
            except Exception as error:
                log(f"[dock] erro ao encerrar: {error}")
            self.dock = None
        marcador = self._marcador_taskbar()
        if ativo and self.dock is not None and self.perms.get("dock_esconder_taskbar"):
            if plataforma.esconder_taskbar() and marcador is not None:
                marcador.write_text("1")        # sobrevive a um travamento: o próximo início restaura
        else:
            # forçar só quando um marcador de execução anterior prova que fomos nós que escondemos
            plataforma.restaurar_taskbar(forcar=marcador is not None and marcador.exists())
            if marcador is not None:
                marcador.unlink(missing_ok=True)
        if self.dock is not None:
            self.dock.reposicionar()

    def _marcador_taskbar(self):
        memoria = getattr(getattr(self, "paths", None), "memory", None)
        return Path(memoria) / "taskbar_escondida.flag" if memoria else None

    def floats_allowed(self):
        """Painéis sempre na tela: só no modo teste."""
        return self.perms["modo_teste"] and self.floats_base()

    def floats_base(self):
        """Painéis abertos à mão: só some se o pet estiver desligado, escondido ou cobrido por tela cheia."""
        return (self.perms["ativo"] and not self.hidden
                and (not self.fullscreen or self.perms["tela_cheia"]))

    def _ilha_solo_ativa(self):
        """Modo um-persona-só: ligado, ilha ligada e ilha é a WebEngine (que tem o mascote)."""
        return bool(self.perms.get("ilha_solo") and self.perms.get("ilha")
                    and getattr(getattr(self, "ilha", None), "ponte", None) is not None)

    def update_visibility(self):
        """Decide se o pet aparece (ligado, não escondido, sem tela cheia, sem pânico) e mostra ou esconde tudo junto."""
        base = (
            self.perms["ativo"]
            and not self.hidden
            and (not self.fullscreen or self.perms["tela_cheia"])
        )
        # modo um-persona-só: descansando na ilha = o pet some (só o mascote fica)
        visible = (base and self.perms.get("pet_na_tela", True)
                   and not (self._ilha_solo_ativa() and not self._solo_livre))
        if visible != self.pet.isVisible():
            self.pet.setVisible(visible)
            if not visible:
                self.behavior.drop_carried()
                self.pet.cancel_interaction()        # escondido ou desligado no meio do arraste
                self.senses.set_dragging(False)
        self.mischief.set_visible(visible)
        if not self.perms["travessuras"] and self.mischief.things:
            self.clear_things()                      # travessuras desligadas: o que estava na tela sai
        self.mesa.set_visible(visible)
        self.castigo.set_visible(visible)
        if not visible:
            self.revolucao.esconder()
        self.floats.sync(self.floats_allowed(), self.floats_base())
        self.protest_ctl.set_visible(visible, self.asleep)
        self.sad_ctl.set_visible(visible, self.asleep)
        if not visible:
            self.castigo.pausar(self.pet_state)
        bola_visivel = visible and self.perms["bolinha"] and not self.ball_stored
        if not bola_visivel:
            self.ball.cancel_drag()                  # guardada ou escondida na mão: larga
        self.ball.setVisible(bola_visivel)
        self.ilha.setVisible(base and self.perms.get("ilha"))      # no modo solo a ilha fica mesmo com o pet dentro dela
        if not visible or not self.perms["fogos"]:
            self.festa.fogos.recolher()
        self.tray.set_state(self.paused, self.hidden, self.perms["modo_teste"])

    def open_settings(self):
        """Abre a tela de configurações (ou traz para frente se já estiver aberta)."""
        if self.settings and self.settings.isVisible():
            self.settings.raise_()
            return
        self.settings = SettingsDialog(self.perms, self.paths, first_run=False)
        self.settings.changed.connect(self.apply_perms)
        self.settings.wipe_all.connect(self.wipe_all_data)
        self.settings.history_wiped.connect(self.timeline.discard)
        self.settings.show()

    def toggle_floating(self):
        """Mostra ou esconde os painéis de teste."""
        self.floats.toggle_tray(self.floats_allowed(), self.floats_base())

    def toggle_pause(self):
        """Pausa ou retoma: na pausa a rede e os sentidos param, e os prazos são empurrados para não 'vencerem' de uma vez."""
        self.paused = not self.paused
        self._atualizar_parada()
        self.festa.fogos.pausar(self.paused)
        self.update_visibility()

    def _atualizar_parada(self):
        """Marca quando o pet parou (pausa ou pânico) e, ao voltar, empurra os prazos pelo tempo parado."""
        now = time.monotonic()
        parado_agora = self.paused or not self.perms["ativo"]
        if parado_agora:
            if self._pausado_em is None:
                self._pausado_em = now
        elif self._pausado_em is not None:
            parado = now - self._pausado_em
            self.memory.deslocar(parado)                     # o tempo parado não expira episódios
            self.castigo.deslocar(parado)                    # nem a fuga, a entrada e o cartaz
            self.mesa.deslocar(parado)                       # nem o pedido de trabalho
            self.conditioning.deslocar(parado)               # nem as janelas de condicionamento
            self._pausado_em = None
            self._ultimo_think = now                         # a retomada não cobra o tempo parado

    def menu_close(self):
        """Esconde o pet pelo menu (sem desligar)."""
        self.hidden = True
        self.update_visibility()

    def toggle_hidden(self):
        """Esconde ou mostra o pet."""
        self.hidden = not self.hidden
        self.update_visibility()

    def clear_things(self):
        """Tira as travessuras que estão na tela."""
        self.mischief_ctl.clear()

    def panic(self):
        """Desliga tudo e grava: só volta quando você religar na tela inicial."""
        self.store.panic()
        self._atualizar_parada()
        self.pet.cancel_interaction()
        self.clear_things()
        self.protest_ctl.drop_sign()
        self.sad_ctl.drop_sign()
        if self.settings:
            self.settings.set_active(False)
        self.update_visibility()
        self.tray.icon.showMessage(
            config.APP_NOME, f"Pânico: {config.APP_NOME} desligado. Religue em Configurações.",
            QSystemTrayIcon.Warning, 4000,
        )

    def wipe_all_data(self):
        """Apaga a pasta memory/ inteira e fecha. Nada é gravado depois disso, nem o log."""
        self.wiping = True
        log_module.desligar_arquivo()
        # Libera os perfis WebEngine (ilha e WhatsApp Web) antes de apagar memory/:
        # eles mantêm cookies e caches bloqueados lá dentro enquanto vivos.
        try:
            self.ilha.shutdown()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            QApplication.processEvents()
        except Exception as error:
            print(f"[dados] erro ao liberar perfis antes de apagar: {error}")
        falhas = store.apagar_pasta(self.paths.memory) if self.paths.memory.exists() else []
        if falhas or self.paths.memory.exists():
            print(f"[dados] não consegui apagar tudo: {falhas or self.paths.memory}")
            lista = "\n".join(falhas[:5]) or str(self.paths.memory)
            QMessageBox.warning(
                self.settings, "Não foi possível apagar tudo",
                f"Alguns dados continuam em {self.paths.memory}. O programa vai fechar; feche o que possa "
                f"estar usando esses arquivos e tente de novo.\n\nArquivos que falharam:\n{lista}",
            )
        else:
            print("[dados] tudo apagado pelo usuário")
        self.quit()

    def save(self):
        """Grava o estado do pet e do app (não grava depois de 'apagar tudo')."""
        if self.wiping:
            return
        for nome, gravar in (
            ("o cérebro", lambda: self.brain.save(str(self.state_file))),
            ("a homeostase", lambda: self.drives.save(self.pet_paths.drives)),
            ("a memória", self.memory.save),
            ("a convivência", self.convivencia.salvar),
            ("o cantinho", self.castigo.salvar),
            ("o condicionamento", self.conditioning.save),
            ("o protesto", self.protest_ctl.save),
            ("a tristeza", self.sad.save),
            ("o segundo cérebro", self._salvar_segundo_cerebro),
        ):
            try:
                gravar()
            except Exception as error:       # uma parte com problema não impede as outras nem o fechamento
                log(f"[app] não salvou {nome}: {error}")
        if self.perms["modo_teste"]:
            sleeping = "  (dormindo)" if self.asleep else ""
            log(f"[homeostase] {self.drives.describe()}{sleeping}")
            log("[condicionamento] " + "  ".join(f"{k} {v:.2f}" for k, v in self.conditioning.V.items()))
            learned = self.brain.learned_summary()
            if learned:
                log("[aprendizado] " + "  ".join(f"{c}->{post} {w:+.3f}" for c, post, w in learned))

    def _salvar_segundo_cerebro(self):
        """Grava no vault do Obsidian o diário pendente e o resumo do que ele aprendeu."""
        self.cerebro2.salvar(
            self.brain.learned_summary(), dict(self.conditioning.V),
            {"fugas": self.castigo.vitorias["fugir"], "rancor": self.castigo.rancor,
             "receio": self.castigo.receio},
            {"energia": self.drives.energy, "estimulo": self.drives.stimulation,
             "contato": self.drives.contact},
            self.pet_state.emotion,
        )

    def quit(self):
        """Salva tudo e fecha o programa; um erro no caminho nunca impede de fechar."""
        try:
            self.floats.shutdown()
        except Exception as error:
            log(f"[app] erro ao encerrar painéis flutuantes: {error}")
        try:
            vigia = getattr(self, "lag_watchdog", None)
            if vigia is not None:
                vigia.parar()
        except Exception as error:
            log(f"[app] erro ao parar o vigia de travadas: {error}")
        try:
            dock = getattr(self, "dock", None)
            if dock is not None:
                dock.shutdown()
                self.dock = None
            plataforma.restaurar_taskbar()
            marcador = self._marcador_taskbar()
            if marcador is not None:
                marcador.unlink(missing_ok=True)
        except Exception as error:
            log(f"[app] erro ao encerrar o dock: {error}")
        try:
            self.ilha.shutdown()
        except Exception as error:
            log(f"[app] erro ao encerrar chat local: {error}")
        try:
            self.save()
            self.mesa.fechar()
            self.festa.fechar()
            self.revolucao.fechar()
            if not self.wiping:
                self.protest_ctl.drop_sign()
                self.sad_ctl.drop_sign()
                if self.perms["rotina"]:
                    self.timeline.close()
                self.mischief.clear()
        except Exception as error:
            log(f"[app] erro ao fechar: {error}")
        finally:
            self.tray.icon.hide()
            QApplication.quit()
