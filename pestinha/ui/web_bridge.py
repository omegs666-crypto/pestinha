"""Ponte entre a ilha em HTML (QWebChannel) e o backend Python.

A página só pode pedir ações de uma lista fixa; não há execução de código vindo da web.
Persistência: apenas os nomes LAYOUT/DIAGRAMA, como JSON validado, em memory/.
Chamadas de rede (Ollama) e áudio rodam em workers; a ponte só troca sinais leves.
"""

import base64
import json
import math
from queue import Empty, SimpleQueue
import re
import threading
import time
from pathlib import Path
import os
import shutil

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from .. import log as log_module
from ..automacao import pc
from ..body.desenho_rosto import CAMPOS_DE_COR, PADRAO
from .. import config, plataforma
from ..config import EMOTION_NAMES
from ..core.emotion import EYE_SHAPES
from ..mind.chat_voice import ChatVoice
from ..mind.convivencia import ler_persona, prompt_fala
from ..mind.narrador import Narrador, escolher_modelo, limpar_frase, prompt_insight
from ..automacao import midia
from ..mind.ollama_local import OllamaLocal
from ..sense import falar as falar_mod
from ..sense import ouvir as ouvir_mod
from ..sense.envelope import envelope_wav
from ..sense.audio import CapturaLoopback
from ..sense.documentos import extrair_texto
from ..sense.intencao import interpretar_resposta, prompt_intencao
from ..compacta import notas as notas_arquivo
from ..compacta.lembretes import Lembretes
from ..automacao import piloto as piloto_mod
from ..automacao.ferramentas_agente import (construir_registro_completo, executar_plano_com_pausa, ferramenta_direta, liberar_agente, plano_do_modelo,
                                            prompt_plano, parar_agente, validar_cfg, executar_plano, NIVEIS as NIVEIS_AGENTE)
from ..sense.arquivos_jorge import buscar_arquivo, ler_texto, pastas_padrao
from ..sense.comando_voz import ENDERECOS_CHAT, acao_para, eh_acordar, eh_confirmacao, eh_descanso, eh_pergunta, eh_piloto_parar, eh_ruido, eh_tarefa, extrair_comando, nome_arquivo_pedido, objetivo_piloto, passos_voz, pedido_modo_piloto, pedido_vozid, pergunta_acao, resposta_acao, tirar_endereco, eh_consulta_ferramenta, eh_pedido_de_acao, normalizado, PERGUNTA_ACOES
from ..sense import senses, vozid as vozid_mod
from ..compacta.bem_estar import Pausas
from ..automacao import sistema as sistema_mod
from ..sense.midia_sessao import AjustadorVolume, BuscadorPosicao, ComandoMidia, MIDIA_MS, LeitorMidia

PERSISTIVEIS = {"layout", "voz", "chat"}
LIMITE_PERSISTENCIA = 200_000
PROVEDORES_LLM = {"glm", "openrouter", "ollama", "nvidia", "devin"}
ESTADO_MS = 500
LOGS_A_CADA = 4               # os logs vão junto a cada 2 s: o resto do estado é leve
INSIGHT_MS = 120_000          # o Ollama comenta as métricas a cada 2 min com a ilha visível
FALA_IA_MS = 75_000           # verifica se vale pedir uma fala do pet ao Ollama
INTERVALO_FALA_IA_S = 240.0   # no mínimo 4 min entre falas de IA do pet
NIVEIS_MIN_INTERVALO_S = 1 / 15  # limita eventos para a página sem afetar a vibração visual
PAINEIS = {"neural", "greve"}
VOZ_MAX_CHARS = 900          # o áudio de uma resposta é gerado frase a frase; acima disso demora demais
APARENCIA_ILHA = {"ilha_mascote", "ilha_relogio", "ilha_midia", "ilha_ocultar_sozinha",
                  "letras_online", "clipboard_historico"}
ESTILOS_ILHA = {"classica", "compacta"}
LIMITE_BALAO = 160   # respostas maiores que isso vão para o chat; o balão só avisa
CANCELA_REMOTA = {"nao", "cancela", "cancelar", "deixa", "esquece", "nao enviar"}
PERGUNTA_TELA = ("Analise com calma esta captura de tela e descreva em português do Brasil: qual janela ou "
                 "programa está em foco, o que a pessoa parece estar fazendo, os textos escritos (inclusive "
                 "o conteúdo de editores e bloco de notas) e os botões ou campos importantes. "
                 "Objetivo, em poucas frases, sem markdown.")
HUB_CHAVES = {"ilha_musica_auto", "letras_online", "jorge_visao", "clipboard_historico", "ilha_midia",
              "ilha_relogio", "ilha_mascote", "ilha_ocultar_sozinha", "ilha_estilo", "compacta_abas",
              "home_atalhos", "ativo", "inicio_windows", "pet", "travessuras", "memes", "fotos", "bilhetes",
              "cutucar", "carinho", "arrastar", "pousar_janelas", "escuta_jorge", "agente_niveis",
              "pet_mente", "mente_llm", "ia_arquivos", "pausado", "offline", "narrador",
              "bolinha", "fogos", "tela_cheia", "rotina", "segundo_celebro",
              "voz", "voz_modo", "ilha_solo", "pet_na_tela", "lembrete_agua",
              "lembrete_pausa", "lembrete_olhos", "modo_teste", "mostrar_emocao",
              "voz_conversa_continua", "provedor_llm", "glm_api_key", "glm_modelo", "glm_visao", "clima_cidade",
              "openrouter_key", "openrouter_modelo", "openrouter_visao", "nvidia_key", "nvidia_modelo",
              "whatsapp_transporte",
              "whatsapp_voz_confirma", "whatsapp_canal", "whatsapp_chats",
              "telegram_ativo", "telegram_token", "telegram_chats", "piloto", "vozid",
              "dock_ativo", "dock_posicao", "dock_esconder_taskbar", "dock_zoom",
              "dock_widgets", "dock_fixados"}
ABAS_COMPACTA = ("musica", "busca", "ia", "calendario", "notas", "prateleira", "wallpapers", "clipboard",
                 "monitor", "som", "painel", "grade", "fluxos", "cerebro",
                 "controles", "tempo", "tarefas", "ferramentas", "notificacoes", "chat", "tradutor")
DOCK_POSICOES_HUB = ("rodape", "rodape-cheio", "lateral")


def _dock_fixados_estado(valor):
    """dock_fixados gravado como JSON de perms vira lista para o Hub."""
    try:
        dados = json.loads(valor or "[]")
        return [f for f in dados if isinstance(f, dict) and f.get("caminho")]
    except Exception:
        return []


ATALHOS_INICIO = ("monitor", "som", "grade", "fluxos", "cerebro", "painel", "neural", "chat", "musica",
                  "busca", "ia", "calendario", "notas", "prateleira", "wallpapers", "clipboard",
                  "controles", "tempo", "tarefas", "tradutor")
LETRAS_UIA_INTERVALO_S = 1.0   # releitura da tela de letras do Spotify enquanto toca
LETRAS_UIA_PRAZO_S = 10.0
ARMADO_S = 8.0                  # depois de só "Ok Nucleo", o próximo comando vale por este tempo
CONVERSA_S = 120.0              # depois de uma resposta, você pode seguir falando sem "Ok Nucleo" por este tempo
ECO_S = 0.8                     # cauda depois do áudio parar: o microfone ainda ouve o fim da fala do Núcleo
TURNO_VOZ_MAX_S = 150.0         # resposta de voz sem fim até aqui = sinal perdido; o relógio destrava
LIMITE_DOCUMENTO = 15_000_000   # bytes: PDF/Word acima disso não são lidos
HISTORICO_VOZ = 8              # turnos guardados para a conversa por voz
PILOTO_OCIOSO_S = 120.0        # sem ordem nem passo, o modo piloto desliga sozinho
ACOES_JANELA = {"tecla", "focar_janela", "janela_monitor", "janela_fechar", "clique"}
# ferramentas sem Qt (subprocess, psutil, UIA, rede, arquivo): rodam direto na thread do plano/piloto
ACOES_SEM_QT = {"tela_ler", "tela_clicar", "tela_digitar", "tela_teclas", "tela_rolar", "tela_apontar",
                "clima", "cotacao", "noticias", "web_pesquisar", "http_pedir", "traduzir",
                "tarefa_encerrar", "evento_criar", "notas_ler", "notas_anotar", "clipboard_ler",
                "prateleira_ler", "prateleira_adicionar", "wallpaper_definir",
                "abrir_app", "fechar_app", "musica"} | ACOES_JANELA
PARAR_CURTO = {"para", "pare", "parar", "chega"}
LETRAS_UIA_PAUSADO_S = 3.0     # pausado, a linha destacada não anda
LIMITE_REGIAO = 4_000


def _percentual(valor):
    """Número do backend como percentual 0–100; qualquer valor ruim vira 0."""
    try:
        return round(min(1.0, max(0.0, float(valor))) * 100)
    except (TypeError, ValueError):
        return 0


def _identidade_midia(dados):
    campos = [str(dados.get(chave) or "").strip() for chave in ("app", "titulo", "artista")]
    album = str(dados.get("album") or "").strip()
    if album:
        campos.append(album)
    try:
        duracao = round(float(dados.get("duracao") or 0), 2)
    except (TypeError, ValueError):
        duracao = 0
    if duracao:
        campos.append(str(duracao))
    return "|".join(campos)


class Ponte(QObject):
    """Objeto registrado no QWebChannel como `ponte`."""

    estado = Signal(str)
    regiao = Signal(int, int, int, int)
    movimento = Signal(int, int)
    soltou = Signal()
    aviso = Signal(str)
    narrador_estado = Signal(str)
    niveis = Signal(str)
    audio_estado = Signal(str)
    modelos = Signal(str)
    token = Signal(str)
    chat_fim = Signal()
    erro = Signal(str)
    transcrito = Signal(str)
    voz_nivel = Signal(float)       # volume do microfone enquanto você fala (0..1): move a onda e o Jorge
    voz_estado = Signal(str)
    modo_jorge = Signal(bool)       # conversa com o Jorge: o verde some e o amarelo anima
    jorge_humor = Signal(str)       # ocioso, escutando, pensando, falando ou erro: anima o Jorge amarelo
    documento_extraido = Signal(str)  # texto de um PDF ou Word enviado ao chat (ou None)
    intencao_pronta = Signal(str, str)   # (pedido, JSON escolhido pelo modelo) vindo do worker
    plano_pronto = Signal(str, str)      # (pedido, JSON com os passos do plano) vindo do worker
    abrir_aba = Signal(str)              # nome da aba da ilha compacta para a página mostrar
    visao_pronta = Signal(str)           # descrição da tela vinda do modelo com visão
    nuvem_voz_pronta = Signal(str)       # resposta de voz vinda de um provedor remoto
    voz_nuvem_erro = Signal(str)
    chat_nuvem_pronto = Signal(int, str, str)  # (id, texto, erro) do chat remoto
    whatsapp_preparacao_pronta = Signal(str)  # prévia local da mensagem, em JSON
    whatsapp_envio_pronto = Signal(str)       # resultado do envio confirmado, em JSON
    whatsapp_web_conectar = Signal()
    chat_voz = Signal(str)          # cada fala da conversa por voz vai para o chat, como se fosse digitada
    canal_mensagem = Signal(str, str, str, str, bool)  # (canal, remetente, alvo, texto, quer_voz)
    canal_qr = Signal(str, str)     # (dados, arte ascii) — QR de pareamento do WhatsApp
    canal_status = Signal(str)      # status da sessão do canal (connected/disconnected)
    canal_erro = Signal(str)        # falha do canal (sem Node, rede, bridge quebrada)
    na_ui = Signal(object)          # função que uma thread (Piloto) precisa rodar na interface
    mostrar_chat = Signal()         # abre o chat quando uma escolha interativa precisa ser mostrada
    devin_voz = Signal(str)         # "Ok chat ...": a página envia a frase ao Devin como mensagem
    modo_piloto = Signal(bool)
    devin_cfg = Signal(str)         # JSON: modo/modelo atuais + opções da sessão Devin
    devin_ferramenta = Signal(str)  # JSON: tool_call/tool_call_update/plan da sessão Devin
    voz_modelo = Signal(str)        # "pronto", "ausente", "baixando", erro
    voz_download = Signal(int)
    tts_estado = Signal(str)        # voz fixa (Kokoro): "pronto", "ausente", "baixando", erro
    tts_download = Signal(int)
    modelo_pull = Signal(str)         # progresso do ollama pull do modelo fixo (JSON)
    envelope = Signal(str)          # volume da fala do LLM ao longo do tempo (para a vibração do chat)
    desgrudou = Signal()            # a pílula saiu do topo (o usuário a puxou para baixo)
    janela_pedida = Signal(str)     # abrir o editor de um diagrama em tela cheia ("persona" ou "automacao")
    hub_pedido = Signal()           # a página pediu o Hub — ele é uma janela própria, não uma vista
    grafo_mudou = Signal(str, str, str)   # (nome, quem salvou, dados já validados): avisa todas as telas abertas
    modo_mudou = Signal(str)        # "topo" (encostada) ou "livre"
    gesto = Signal(str)             # interação no pet Qt ("cutucada"|"carinho"|"arremesso") p/ o mascote reagir
    emocao = Signal(str)            # a emoção mudou AGORA (o snapshot de 500 ms chegaria atrasado)
    solo_livre = Signal(bool)       # modo um-persona-só: True = ele saiu da ilha (o mascote some)
    midia = Signal(str)             # música do Windows (JSON), ou "" quando não há sessão de mídia
    _letras_online_prontas = Signal()   # interno: a busca LRCLIB terminou numa thread
    _letras_spotify_prontas = Signal()  # interno: a leitura da tela de letras do Spotify terminou
    midia_seek_resultado = Signal(str, bool)
    midia_volume_resultado = Signal(str, bool)
    ocultar = Signal()              # "limpar tela": a ilha vira a faixa do rodapé (a janela decide)
    ping_web = Signal()             # batimento da ilha: a página marca que o sinal chegou
    _pc_acao_pronta = Signal(object, str, str)   # interno: (cfg, comando, texto) do worker de abrir/fechar

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.whatsapp_web = None
        self.offline = False
        self.modo = "topo"
        self._ultimo_texto = ""
        self._ollama = OllamaLocal(self)
        self._voz = ChatVoice(self)
        self._captura = None
        self._capturas_parando = []
        self._audio_monitorando = False
        self._midia_visualizando = False
        self._captura_conectada = False
        self._ultimo_nivel_emitido = 0.0
        self._fechando = False
        self.vista_atual = "home"
        self._timer = QTimer(self)
        self._timer.setInterval(ESTADO_MS)
        self._timer.timeout.connect(self._emitir_estado)
        self._ollama.models_ready.connect(lambda nomes: self.modelos.emit(json.dumps(list(nomes))))
        self._ollama.token.connect(self.token)
        self._ollama.chat_finished.connect(self.chat_fim)
        self._ollama.chat_finished.connect(self._finalizar_audio_espera_imagem)
        self._ollama.error.connect(self.erro)
        self._ollama.response_limited.connect(lambda: self.erro("Resposta longa demais: o texto foi limitado."))
        self._ollama.speech_ready.connect(self._envelope_fala)      # antes de tocar: a vibração começa junto com o som
        self._ollama.speech_ready.connect(self._voz.play_wav)
        self._ollama.speech_failed.connect(self._voz_de_reserva)
        self._ollama.pull_progress.connect(
            lambda d: self.modelo_pull.emit(json.dumps(d)))
        self._ollama.pull_finished.connect(self._modelo_baixado)
        self._voz.transcribed.connect(self.transcrito)
        self.transcrito.connect(self._voz_para_automacao)
        self._voz.error.connect(self.erro)
        self._voz.activity_changed.connect(self.voz_estado)
        self._voz.activity_changed.connect(self._voz_atividade)
        # narrador: regras locais a cada estado + insight do Ollama num cliente separado do chat
        self._narrador = Narrador()
        self.narrador_ligado = True
        self.narrador_auto = False        # comentários sem interação saem; o narrador responde só quando você pede
        self._modelos = []
        self._modelo_preferido = ""
        self._insight = ""
        self._pedindo_insight = False
        self._falhou_insight = False
        self._ollama_narrador = OllamaLocal(self)
        self._ollama_narrador.token.connect(self._insight_token)
        self._ollama_narrador.chat_finished.connect(self._insight_fim)
        self._ollama_narrador.error.connect(self._insight_erro)
        # conversa por voz: perguntas vão ao Jorge num cliente próprio; a resposta vai para a ilha
        self._ollama_voz = OllamaLocal(self)
        self._ollama_voz.token.connect(self._voz_token)
        self._ollama_voz.chat_finished.connect(self._voz_fim)
        self._ollama_voz.error.connect(self._voz_erro)
        self._voz_resposta = ""
        self._modelo_voz = ""
        self._pendente_voz = None
        self._whatsapp_pendente = None
        self._whatsapp_escolha_pendente = None
        self._lag_relatos = 0
        self._lag_ultimo = 0.0
        self._whatsapp_operacao = 0
        self._whatsapp_preparando = False
        self._whatsapp_envio_operacao = 0
        self._chat_nuvem_id = 0
        self.hub_grupo = ""             # aba em que o Hub deve abrir
        self._armado_chat_ate = 0.0      # depois de só "Ok chat", a próxima frase vai para o Devin
        self._canais_info = {}           # status, erro e QR dos canais, mostrados no Hub
        self._devin = None               # cliente ACP (mind/devin.py), criado no primeiro uso
        self._devin_perms = {}           # token -> (responder, [optionId]) de permissões do agente
        self._devin_perm_seq = 0
        self._indice_fala_analise = 0
        self._audio_imagem_ativa = False
        self._audio_imagem_texto = ""
        self._audio_imagem_tocou = False
        self._timer_audio_imagem = QTimer(self)
        self._timer_audio_imagem.setSingleShot(True)
        self._timer_audio_imagem.timeout.connect(self._tocar_audio_espera_imagem)
        self._plano_pendente = None
        self._plano_origem = {}
        self._piloto = None              # thread do Modo Piloto quando está dirigindo a tela
        self._modo_piloto = False        # ligado, fala sem "Ok Núcleo" vira ordem para o piloto
        self._modo_piloto_ate = 0.0
        self._vigia = piloto_mod.Vigia()
        self._timer_piloto = QTimer(self)
        self._timer_piloto.timeout.connect(self._vigiar_piloto)
        self._vozid_capturando = None    # lista enquanto "aprende minha voz" recolhe amostras
        self._vozid_amostras = None      # amostras da última fala, consumidas pelo comando seguinte
        self._pausas = Pausas()
        self._timer_bem_estar = QTimer(self)
        self._timer_bem_estar.timeout.connect(self._tick_bem_estar)
        self._timer_bem_estar.start(30_000)
        self._vozid_avisou = 0.0
        self._ouvindo_ate = 0.0
        self._escuta = None
        self._armado_ate = 0.0
        self._conversa_ate = 0.0
        self._sessao_tarefa = False
        self._ultima_resposta_acao = ""
        self._pedidos_nao_atendidos = []
        self._auditoria = []
        self.intencao_pronta.connect(self._intencao_recebida)
        self.plano_pronto.connect(self._plano_recebido)
        self.visao_pronta.connect(self._visao_recebida)
        self._pc_acao_pronta.connect(self._pc_acao_concluida)
        self.nuvem_voz_pronta.connect(self._voz_nuvem_recebida)
        self.voz_nuvem_erro.connect(self._voz_provedor_erro)
        self.chat_nuvem_pronto.connect(self._chat_nuvem_recebido)
        self.whatsapp_preparacao_pronta.connect(self._whatsapp_preparado)
        self.whatsapp_envio_pronto.connect(self._whatsapp_enviado)
        self._timer_whatsapp = QTimer(self)
        self._timer_whatsapp.setSingleShot(True)
        self._timer_whatsapp.timeout.connect(self._expirar_whatsapp)
        self._dormindo = False           # "vai dormir": ignora a conversa ambiente até "Ok Núcleo, acorda"
        self._historico_voz = []
        self._turno_voz = None
        self._turno_voz_desde = 0.0
        self._voz_tocando = False        # áudio do Núcleo saindo do PC de verdade (sinal do player)
        self._eco_ate = 0.0              # cauda de eco depois que o áudio para
        self._ultimo_aviso_txt = ""      # última fala do Núcleo: comparação para reconhecer o eco
        self._falando_ate = 0.0
        self._modo_jorge_ultimo = False
        self._humor_ultimo = ""
        self._erro_ate = 0.0
        self._timer_modo_jorge = QTimer(self)
        self._timer_modo_jorge.setInterval(400)
        self._timer_modo_jorge.timeout.connect(self._emitir_modo_jorge)
        self._ollama.models_ready.connect(self._guardar_modelos)
        self._timer_insight = QTimer(self)
        self._timer_insight.setInterval(INSIGHT_MS)
        self._timer_insight.timeout.connect(self.pedir_insight)
        # falas do pet geradas pelo Ollama local (cliente próprio, em worker)
        self._contador = 0
        self._pedindo_fala = False
        self._fala_ia = ""
        self._ultima_fala_ia = -1e9
        self._ollama_falas = OllamaLocal(self)
        self._ollama_falas.token.connect(self._falas_token)
        self._ollama_falas.chat_finished.connect(self._falas_fim)
        self._ollama_falas.error.connect(self._falas_erro)
        self._timer_falas = QTimer(self)
        self._timer_falas.setInterval(FALA_IA_MS)
        self._timer_falas.timeout.connect(self.pedir_fala_ia)
        # música do Windows: leitura da sessão de mídia em QThread, só emite quando muda
        self._leitor_midia = LeitorMidia(self)
        self._leitor_midia.lido.connect(self._midia_lida)
        self._midia_ultima = ""
        self._midia_app_preferido = None
        self._midia_identidade = ""
        self._midia_falhas_leitura = 0
        self._letras_spotify_cache = None
        self._letras_spotify_resultados = SimpleQueue()
        self._leitor_letras_spotify = None
        self._letras_spotify_proxima = 0.0
        self._letras_spotify_inicio = 0.0
        self._midia_dados = None
        self._letras_online_cache = None          # (identidade, [(ms, linha)]) da faixa atual
        self._letras_online_resultados = SimpleQueue()
        self._letras_online_pedida = ""
        self._letras_online_prontas.connect(self._reemitir_midia)
        self._letras_spotify_prontas.connect(self._reemitir_midia)
        # tocando no Spotify, a linha destacada é relida a cada segundo (o ciclo da sessão é de 3 s)
        self._timer_letras_spotify = QTimer(self)
        self._timer_letras_spotify.setInterval(int(LETRAS_UIA_INTERVALO_S * 1000))
        self._timer_letras_spotify.timeout.connect(self._reemitir_midia)
        self._buscadores_midia = []
        self._comandos_midia = []
        self._ajustadores_volume = []
        self._timer_midia = QTimer(self)
        self._timer_midia.setInterval(MIDIA_MS)
        self._timer_midia.timeout.connect(self._pedir_midia)
        # canais remotos (Telegram/WhatsApp): mensagens de fora viram turnos da mente.
        # Os callbacks chegam de threads do canal; canal_mensagem empilha na thread da UI.
        self._canais = {}
        self._canais_cfg = {}
        self._remoto = None            # turno remoto: canal, alvo, partes, aviso, ate, entregue
        self._ultimo_alvo_remoto = {}  # canal → último chat que falou (alvo padrão do envio)
        self._turno_do_canal = False
        self.na_ui.connect(self._rodar_na_ui)
        self.canal_mensagem.connect(self._canal_mensagem)
        self.canal_qr.connect(self._canal_qr)
        self.canal_status.connect(self._canal_status)
        self.canal_erro.connect(self._canal_falhou)
        self.token.connect(self._remoto_token)
        self.chat_voz.connect(self._remoto_chat_voz)
        self.chat_fim.connect(self._remoto_fim)
        self.erro.connect(self._remoto_erro)

    # ----- ciclo de vida -----
    def iniciar(self):
        self._timer.start()
        self._timer_midia.start()
        self._pedir_midia()
        self._sincronizar_escuta()
        self._sincronizar_canais()
        self._timer_modo_jorge.start()
        self._emitir_estado()

    def parar(self):
        self._timer.stop()
        self._timer_insight.stop()
        self._timer_falas.stop()
        self._timer_midia.stop()
        self._timer_letras_spotify.stop()

    def shutdown(self):
        """Encerra workers de rede, voz e áudio ao fechar a ilha."""
        self._fechando = True
        if self._devin is not None:
            self._devin.fechar()
        for canal in tuple(self._canais.values()):
            try:
                canal.parar()
            except Exception:
                pass
        self._canais.clear()
        self._timer_modo_jorge.stop()
        self._timer_whatsapp.stop()
        self._whatsapp_pendente = None
        self._whatsapp_escolha_pendente = None
        self._whatsapp_operacao += 1
        self._whatsapp_preparando = False
        self.parar()
        self._leitor_midia.wait(3000)
        for buscador in self._buscadores_midia:
            if buscador.isRunning():
                buscador.wait(3000)
        self._buscadores_midia.clear()
        for comando in self._comandos_midia:
            if comando.isRunning():
                comando.wait(3000)
        self._comandos_midia.clear()
        for worker in self._ajustadores_volume:
            if worker.isRunning():
                worker.wait(3000)
        self._ajustadores_volume.clear()
        self._midia_visualizando = False
        self.audio(False)
        for captura in tuple(self._capturas_parando):
            if captura.isRunning():
                captura.wait(3000)
        self._ollama.shutdown()
        self._ollama_narrador.shutdown()
        self._ollama_falas.shutdown()
        self._voz.shutdown()
        if self._piloto is not None:
            self._piloto.parar()
        for nome in ("_ouvinte", "_escuta", "_baixador", "_sintetizador", "_baixador_tts"):
            tarefa = getattr(self, nome, None)
            if tarefa is not None and tarefa.isRunning():
                tarefa.requestInterruption()
                cancelar = getattr(tarefa, "cancel", None)
                if callable(cancelar):
                    cancelar()
                tarefa.wait()

    # ----- falas do pet (balões) -----
    def anunciar(self, texto, tom="calmo", origem="pet"):
        """Um balão do pet (ou da IA dele) no topo da ilha. Não bloqueia: só emite o sinal."""
        self.aviso.emit(json.dumps({"texto": str(texto)[:160], "tom": tom, "origem": origem}, ensure_ascii=False))

    @Slot()
    def pedir_fala_ia(self):
        """Pede ao Ollama uma fala do pet no jeito dele, com o que ele lembra de você (worker)."""
        app = self.app
        if not app.persona.ia or self.offline or self._pedindo_fala or app.paused or not app.pet.isVisible():
            return
        agora = time.monotonic()
        modelo = escolher_modelo(self._modelos, self._modelo_preferido)
        if not modelo or agora - self._ultima_fala_ia < INTERVALO_FALA_IA_S:
            return
        self._pedindo_fala = True
        self._fala_ia = ""
        self._ultima_fala_ia = agora
        mensagens = prompt_fala(app.nome, ler_persona(app.conteudo.proprio), self.snapshot()["emocao"].lower(),
                                app.convivencia.fatos(), app.voz.exemplos(8))
        self._ollama_falas.chat_stream_async(modelo, mensagens)

    def _falas_token(self, pedaco):
        self._fala_ia = (self._fala_ia + pedaco)[-2_000:]

    def _falas_fim(self):
        texto = limpar_frase(self._fala_ia)
        self._pedindo_fala = False
        self._fala_ia = ""
        if texto:
            self.app.falar_pet(texto, "calmo", "ollama")

    def _falas_erro(self, mensagem):
        self._pedindo_fala = False
        self._fala_ia = ""
        log_module.log(f"[falas] Ollama não respondeu ao pet: {mensagem}")

    # ----- janela: a página informa a área visível (o resto deixa o clique passar) -----
    @Slot(int, int)
    def arrastar(self, dx, dy):
        """A barra foi arrastada: a janela acompanha o mouse (limites aplicados pela janela)."""
        self.movimento.emit(max(-4000, min(4000, int(dx))), max(-4000, min(4000, int(dy))))

    @Slot()
    def soltar(self):
        self.soltou.emit()

    @Slot()
    def desgrudar(self):
        self.desgrudou.emit()

    @Slot(result=str)
    def modo_inicial(self):
        return self.modo

    def definir_modo(self, modo):
        self.modo = modo
        self.modo_mudou.emit(modo)

    @Slot(result=str)
    def aparencia_pet(self):
        """Cores do rosto do pet e a forma dos olhos por emoção (mesma fonte do desenho Qt)."""
        ap = getattr(getattr(self.app, "pet", None), "aparencia", None) or PADRAO
        return json.dumps({
            "cores": {campo: getattr(ap, campo).name() for campo in CAMPOS_DE_COR},
            "acessorios": {nome: cor.name() for nome, cor in ap.acessorios},
            "bracos": ap.bracos.name() if ap.bracos else None,
            "olhos": EYE_SHAPES,
        })

    @Slot(str)
    def mascote_interacao(self, acao):
        """O mascote da ilha é o mesmo pet: o gesto dele entra pelos mesmos caminhos do pet Qt."""
        alvo = {"cutucada": "on_poke", "carinho": "menu_caress", "carinho_forte": "on_double_click"}.get(acao)
        fn = getattr(self.app, alvo or "", None)
        if fn:
            fn()

    @Slot(str)
    def jslog(self, texto):
        """Depuração: mensagens do JS da ilha vão para o log (descobrir por que um gesto não pega)."""
        log_module.log(f"[ilha-js] {str(texto)[:200]}")

    @Slot()
    def mascote_recolher(self):
        fn = getattr(self.app, "voltar_a_dormir_na_ilha", None)
        if fn:
            fn()

    @Slot()
    def mascote_liberar(self):
        """Você puxou o mascote para fora da ilha (modo um-persona-só): ele aparece na tela."""
        fn = getattr(self.app, "liberar_da_ilha", None)
        log_module.log(f"[solo] mascote_liberar recebido; app tem liberar_da_ilha={fn is not None}")
        if fn:
            fn()

    # ----- aba Cérebro: a memória dele como grafo (estilo Obsidian) -----

    # rótulos amigáveis das pistas do condicionamento; quantos episódios recentes entram no grafo
    ROTULOS_PISTA = {"PRESS": "pressão no corpo", "APPROACH": "você por perto", "PLACA": "placa do castigo"}
    EPISODIOS_NO_GRAFO = 14

    @Slot(result=str)
    def grafo(self):
        """Mapa da memória do pet (nós + arestas em JSON) — o "cérebro" visível na aba Cérebro."""
        try:
            dados = self._grafo_memoria()
        except Exception as error:            # memória corrompida não derruba a ilha
            log_module.log(f"[ilha-web] grafo indisponível: {error}")
            dados = {"nos": [], "arestas": []}
        return json.dumps(dados, ensure_ascii=False)

    def _grafo_memoria(self):
        """Junta episódios, aprendizado por contexto, pistas e drives num grafo só.

        Nós: pet (centro), emocao, acao, contexto (atividade), episodio, drive e pista.
        Arestas: episódio→o que envolveu; contexto→ação com a valência aprendida; pistas e drives→pet.
        """
        app = self.app
        memoria = getattr(app, "memory", None)
        drives = getattr(app, "drives", None)
        condicionamento = getattr(app, "conditioning", None)
        estado = getattr(app, "pet_state", None)
        nome = str(getattr(app, "nome", "Pestinha"))[:40]
        emocao = str(getattr(estado, "emotion", "observando") or "observando")[:40]

        nos, arestas, idx = [], [], {}

        def no(id_, tipo, rotulo, **extra):
            """Cria o nó uma vez; chamadas seguintes só acumulam peso/extras."""
            existente = idx.get(id_)
            if existente is not None:
                existente["peso"] = existente.get("peso", 0) + extra.pop("peso", 0)
                existente.update(extra)
                return existente
            n = {"id": id_, "tipo": tipo, "rotulo": rotulo}
            n.update(extra)
            idx[id_] = n
            nos.append(n)
            return n

        def aresta(de, para, **extra):
            arestas.append({"de": de, "para": para, **extra})

        # centro: o pet e como ele está agora
        no("pet", "pet", nome, extra=emocao)
        if drives is not None:
            for chave, rotulo in (("energy", "energia"), ("stimulation", "estímulo"), ("contact", "carinho")):
                valor = _percentual(getattr(drives, chave, 0.0)) / 100
                no(f"drive:{chave}", "drive", rotulo, valor=round(valor, 2))
                aresta("pet", f"drive:{chave}", peso=round(valor, 2))
        no(f"emo:{emocao}", "emocao", emocao, peso=1, agora=True)
        aresta("pet", f"emo:{emocao}", peso=1.0)

        # memória episódica: cada lembrança liga ação + emoção + atividade daquele momento;
        # dormindo, elas se fundem em conceitos por emoção — ele "sonha organizando"
        if memoria is not None:
            episodios = list(getattr(memoria, "recent", []))[-self.EPISODIOS_NO_GRAFO:]
            if getattr(app, "asleep", False) and episodios:
                grupos = {}
                for ep in episodios:
                    _, _, emo_ep = str(ep.get("contexto", "")).partition("|")
                    grupos.setdefault(emo_ep or "calmo", []).append(str(ep.get("acao", "?"))[:24])
                for emo_ep, acoes in grupos.items():
                    cid = f"sonho:{emo_ep}"
                    no(cid, "conceito", f"{len(acoes)} lembranças {emo_ep}", peso=len(acoes), sonho=True)
                    no(f"emo:{emo_ep}", "emocao", emo_ep, peso=1)
                    aresta(cid, f"emo:{emo_ep}", peso=1.0)
                    for acao in sorted(set(acoes)):
                        no(f"acao:{acao}", "acao", acao, peso=1)
                        aresta(cid, f"acao:{acao}", peso=0.5)
            else:
                for ep in episodios:
                    ctx = str(ep.get("contexto", ""))
                    atividade, _, emo_ep = ctx.partition("|")
                    acao = str(ep.get("acao", "?"))[:24]
                    ep_id = f"ep:{ep.get('id') or ep.get('quando', '?')}"
                    no(ep_id, "episodio", acao, quando=str(ep.get("quando", ""))[:19],
                       resultado=str(ep.get("resultado", ""))[:40], valencia=float(ep.get("valencia", 0.0)))
                    no(f"acao:{acao}", "acao", acao, peso=1)
                    aresta(ep_id, f"acao:{acao}", peso=abs(float(ep.get("valencia", 0.0))), valencia=float(ep.get("valencia", 0.0)))
                    if emo_ep:
                        no(f"emo:{emo_ep}", "emocao", emo_ep, peso=1)
                        aresta(ep_id, f"emo:{emo_ep}", peso=0.6)
                    if atividade:
                        no(f"ctx:{atividade}", "contexto", atividade.lower(), peso=1)
                        aresta(ep_id, f"ctx:{atividade}", peso=0.5)

            # o que ele aprendeu por contexto: a força da linha é a valência média da ação ali
            for ctx, acoes in (getattr(memoria, "table", None) or {}).items():
                if not isinstance(acoes, dict):
                    continue
                atividade, _, emo_ctx = str(ctx).partition("|")
                if atividade:
                    no(f"ctx:{atividade}", "contexto", atividade.lower(), peso=0)
                for acao, stats in acoes.items():
                    if not isinstance(stats, (list, tuple)) or len(stats) < 2 or not stats[0]:
                        continue
                    no(f"acao:{acao}", "acao", acao, peso=0)
                    if atividade:
                        aresta(f"ctx:{atividade}", f"acao:{acao}", peso=abs(float(stats[1])), valencia=float(stats[1]))
                    if emo_ctx:
                        aresta(f"emo:{emo_ctx}", f"acao:{acao}", peso=0.3)

        # pistas do condicionamento: o que ele aprendeu a esperar de você
        for pista, forca in (getattr(condicionamento, "V", None) or {}).items():
            no(f"pista:{pista}", "pista", self.ROTULOS_PISTA.get(pista, str(pista).lower()), forca=round(float(forca), 2))
            aresta("pet", f"pista:{pista}", peso=abs(float(forca)), valencia=float(forca))

        # você: o que ele lembra da convivência — as interações mais vividas penduradas em você
        conv = getattr(app, "convivencia", None)
        if conv is not None:
            no("voce", "voce", "você")
            aresta("pet", "voce", peso=1.4)
            for evento, qtd in sorted((getattr(conv, "contagens", None) or {}).items(),
                                      key=lambda kv: -kv[1])[:5]:
                no(f"conta:{evento}", "conta", f"{evento} ×{int(qtd)}", peso=1)
                aresta("voce", f"conta:{evento}", peso=min(1.5, qtd / 20))
            # os pontos são lembranças das suas interações: frases que ele aprendeu
            # ligadas a você, com a valência do que ele sentiu — enche o cérebro
            # mesmo antes das primeiras travessuras (episodes.jsonl)
            for i, (frase, pontos) in enumerate(sorted((getattr(conv, "pontos", None) or {}).items(),
                                                     key=lambda kv: -abs(kv[1]))[:12]):
                val = max(-1.0, min(1.0, float(pontos) / 5))
                no(f"ponto:{i}", "episodio", frase[:34], quando="", resultado="convivência",
                   valencia=val)
                aresta(f"ponto:{i}", "voce", peso=abs(val), valencia=val)

        return {"pet": nome, "emocao": emocao, "dormindo": bool(getattr(app, "asleep", False)),
                "nos": nos, "arestas": arestas}

    # frases dele quando você cutuca um pedaço do próprio cérebro
    def _fala_do_no(self, n):
        tipo, rotulo = n.get("tipo", ""), n.get("rotulo", "?")
        if tipo == "pet":
            return "sou eu! o centro de tudo isso aqui."
        if tipo == "voce":
            return "você! a parte favorita do meu mapa."
        if tipo == "episodio":
            sinal = "deu certo" if (n.get("valencia") or 0) > 0 else "deu ruim"
            return f"aquela vez que eu fiz '{rotulo}'… {sinal} ({n.get('resultado', '')})."
        if tipo == "emocao":
            return f"'{rotulo}'… quando eu tô assim, é por isso que as coisas ligam desse jeito."
        if tipo == "acao":
            return f"'{rotulo}' — eu lembro de todas as vezes que tentei isso."
        if tipo == "contexto":
            return f"quando você tá em '{rotulo}', eu já sei mais ou menos o que esperar."
        if tipo == "drive":
            return f"minha {rotulo} tá em {round((n.get('valor') or 0) * 100)}% agora."
        if tipo == "pista":
            return f"aprendi que '{rotulo}' quer dizer alguma coisa… tô sempre de olho."
        if tipo == "conta":
            return f"'{rotulo}' — a gente já viveu bastante isso juntos."
        if tipo == "conceito":
            return "shhh… tô sonhando com isso agora. as lembranças tão se juntando."
        return f"'{rotulo}'."

    @Slot(str)
    def cutucar_no(self, no_id):
        """Você cutucou um nó do cérebro dele: ele comenta o que aquele pedaço significa."""
        try:
            dados = self._grafo_memoria()
        except Exception:
            return
        alvo = next((n for n in dados.get("nos", []) if n.get("id") == no_id), None)
        if alvo:
            self.aviso.emit(json.dumps({"texto": self._fala_do_no(alvo)[:160], "tom": "calmo",
                                        "origem": "pet"}, ensure_ascii=False))

    @Slot(int, int, int, int)
    def definir_regiao(self, x, y, largura, altura):
        def lim(v):
            return max(0, min(LIMITE_REGIAO, int(v)))
        self.regiao.emit(lim(x), lim(y), max(1, lim(largura)), max(1, lim(altura)))

    # ----- narrador -----
    def _guardar_modelos(self, nomes):
        self._modelos = [str(n) for n in nomes][:256]

    @Slot(str)
    def definir_modelo(self, nome):
        """Modelo escolhido no chat; o narrador o usa se ele for local."""
        self._modelo_preferido = str(nome)[:200]

    @Slot(result=str)
    def clis_ia(self):
        """CLIs de IA instaladas no PC (o Hub mostra em "Suas assinaturas de IA")."""
        import shutil
        comandos = {
            "claude": ["claude"], "gemini": ["gemini"], "codex": ["codex"],
            "cursor": ["cursor-agent", "cursor"], "copilot": ["copilot", "gh-copilot"],
            "devin": ["devin", "devin-desktop"],
        }
        return json.dumps({nome: any(shutil.which(c) for c in cmds) for nome, cmds in comandos.items()})

    @Slot(str)
    def baixar_modelo(self, nome):
        """Baixa o modelo fixo do chat pelo /api/pull (a ilha mostra o progresso)."""
        nome = "".join(c for c in str(nome) if c.isalnum() or c in ":.-_/")[:200]
        if not nome:
            return
        self._ollama.pull_async(nome)

    def _modelo_baixado(self):
        self.modelo_pull.emit(json.dumps({"status": "pronto", "pct": 100}))
        self._ollama.list_models_async()   # a lista se refresca e o chat pega o modelo novo

    @Slot(bool)
    def ligar_narrador(self, ligado):
        self.narrador_ligado = bool(ligado)

    @Slot()
    def pedir_insight(self):
        """Pede ao Ollama uma frase sobre as métricas atuais (worker; a UI não espera)."""
        if not self.narrador_ligado or self.offline or self._pedindo_insight:
            return
        modelo = escolher_modelo(self._modelos, self._modelo_preferido)
        if not modelo:
            return
        self._pedindo_insight = True
        self._insight = ""
        self.narrador_estado.emit("pensando")
        self._ollama_narrador.chat_stream_async(modelo, prompt_insight(self.snapshot(), getattr(self.app, "nome", "Pestinha")))

    def _insight_token(self, pedaco):
        self._insight = (self._insight + pedaco)[-2_000:]

    def _insight_fim(self):
        texto = limpar_frase(self._insight)
        self._pedindo_insight = False
        self._insight = ""
        self.narrador_estado.emit("pronto")
        if texto:
            self._falhou_insight = False
            # com a mente ligada, o insight é do Jorge; desligada, é a IA genérica
            origem = "jorge" if self.app.perms.get("mente_llm", True) else "ollama"
            self.aviso.emit(json.dumps({"texto": texto, "tom": "insight", "origem": origem}, ensure_ascii=False))

    def _insight_erro(self, mensagem):
        self._pedindo_insight = False
        self.narrador_estado.emit("erro")
        if not self._falhou_insight:
            self._falhou_insight = True
            self.aviso.emit(json.dumps({"texto": "Não consegui falar com o Ollama agora.", "tom": "alerta",
                                        "origem": "sistema"}, ensure_ascii=False))
            log_module.log(f"[narrador] {mensagem}")

    # ----- música do Windows (cartão da ilha) -----
    def _pedir_midia(self):
        if not self._leitor_midia.isRunning():
            self._leitor_midia.preferido = self._midia_app_preferido
            self._leitor_midia.start()

    def _iniciar_leitura_letras_spotify(self, identidade, tocando=True):
        agora = time.monotonic()
        if agora < self._letras_spotify_proxima:
            return
        # uma leitura UIA presa (Spotify travado) é abandonada; senão a letra nunca mais muda
        if (self._leitor_letras_spotify is not None and self._leitor_letras_spotify.is_alive()
                and agora - self._letras_spotify_inicio < LETRAS_UIA_PRAZO_S):
            return
        self._letras_spotify_inicio = agora
        self._letras_spotify_proxima = agora + (LETRAS_UIA_INTERVALO_S if tocando else LETRAS_UIA_PAUSADO_S)
        self._leitor_letras_spotify = threading.Thread(
            target=self._ler_letras_spotify, args=(identidade,), daemon=True, name="spotify-lyrics")
        self._leitor_letras_spotify.start()

    def _ler_letras_spotify(self, identidade):
        comtypes_mod = None
        try:
            import comtypes
            comtypes.CoInitialize()
            comtypes_mod = comtypes
            from ..sense.spotify_letras import ler_letras_spotify
            resultado = ler_letras_spotify()
        except Exception as erro:
            log_module.log(f"[midia] leitura de letras Spotify indisponível: {type(erro).__name__}")
            resultado = {"letras": [], "letra_atual": -1, "letras_estado": "indisponivel"}
        finally:
            if comtypes_mod is not None:
                try:
                    comtypes_mod.CoUninitialize()
                except Exception:
                    pass
        self._letras_spotify_resultados.put((identidade, resultado))
        if not self._fechando:
            self._letras_spotify_prontas.emit()

    def _pedir_letras_online(self, identidade, dados):
        if self._letras_online_pedida == identidade:
            return
        self._letras_online_pedida = identidade
        args = (identidade, dados.get("titulo"), dados.get("artista"), dados.get("album"), dados.get("duracao"))
        threading.Thread(target=self._ler_letras_online, args=args, daemon=True, name="lrclib").start()

    def _ler_letras_online(self, identidade, titulo, artista, album, duracao):
        try:
            from ..sense.letras_lrclib import buscar_letras
            linhas = buscar_letras(titulo, artista, album or "", float(duracao or 0))
        except Exception as erro:
            log_module.log(f"[midia] LRCLIB indisponível: {type(erro).__name__}")
            linhas = None
        self._letras_online_resultados.put((identidade, linhas))
        if not self._fechando:
            self._letras_online_prontas.emit()

    def _coletar_letras_online(self):
        while True:
            try:
                identidade, linhas = self._letras_online_resultados.get_nowait()
            except Empty:
                return
            if identidade == self._midia_identidade:
                self._letras_online_cache = (identidade, linhas)

    def _reemitir_midia(self):
        if self._midia_dados:
            self._midia_lida(dict(self._midia_dados), reemissao=True)

    def _coletar_letras_spotify(self):
        while True:
            try:
                identidade, resultado = self._letras_spotify_resultados.get_nowait()
            except Empty:
                return
            if identidade == self._midia_identidade:
                self._letras_spotify_cache = resultado

    def _midia_lida(self, dados, reemissao=False):
        if not dados:
            self._midia_falhas_leitura += 1
            if self._midia_falhas_leitura < 2:
                return
            self._midia_identidade = ""
            self._midia_dados = None
            self._letras_spotify_cache = None
            self._letras_online_cache = None
            self._midia_visualizando = False
            self._sincronizar_captura()
            texto = ""
        else:
            if not reemissao:
                self._midia_falhas_leitura = 0
                self._midia_dados = dict(dados)
            identidade = _identidade_midia(dados)
            if identidade != self._midia_identidade:
                self._midia_identidade = identidade
                self._letras_spotify_cache = None
                self._letras_online_cache = None
                self._letras_online_pedida = ""
                self._letras_spotify_proxima = time.monotonic() + 1.0
            self._coletar_letras_online()
            self._coletar_letras_spotify()
            spotify_tocando = dados.get("app") == "Spotify" and bool(dados.get("tocando"))
            if dados.get("app") == "Spotify":
                self._aplicar_letras(identidade, dados)
            else:
                self._letras_spotify_cache = None
            if spotify_tocando and not self._timer_letras_spotify.isActive() and not self._fechando:
                self._timer_letras_spotify.start()
            elif not spotify_tocando:
                self._timer_letras_spotify.stop()
            self._midia_visualizando = bool(dados.get("tocando"))
            self._sincronizar_captura()
            texto = json.dumps(dados, ensure_ascii=False)
        if texto != self._midia_ultima:
            self._midia_ultima = texto
            self.midia.emit(texto)

    def _aplicar_letras(self, identidade, dados):
        """A letra que o próprio Spotify mostra (texto e linha destacada) vem primeiro: é o que
        a pessoa compara. O LRCLIB, se ligado, fica de reserva para quando a tela de letras do
        Spotify está fechada ou não tem letra."""
        online = bool(self.app.perms.get("letras_online", False))
        dados["letras_online"] = online
        if online and self._letras_online_cache is None:
            self._pedir_letras_online(identidade, dados)
        self._iniciar_leitura_letras_spotify(identidade, bool(dados.get("tocando")))
        spotify = self._letras_spotify_cache
        if spotify and spotify.get("letras"):
            dados.update(spotify)
            dados["letras_fonte"] = "spotify"
            return
        linhas = self._letras_online_cache[1] if online and self._letras_online_cache else None
        if linhas:
            linhas = linhas[:400]
            dados.update({"letras": [texto for _ms, texto in linhas],
                          "letras_tempos": [ms for ms, _texto in linhas],
                          "letra_atual": -1, "letras_estado": "disponiveis", "letras_fonte": "lrclib"})
            return
        if spotify is not None:
            dados.update(spotify)
            dados["letras_fonte"] = "spotify"
        else:
            dados.update({"letras": [], "letra_atual": -1, "letras_estado": "aguardando"})
        if online and self._letras_online_cache is None:
            dados["letras_estado"] = "aguardando"

    @Slot()
    def _captura_conectada_slot(self):
        if self._audio_monitorando:
            self._captura_conectada = True
            self.audio_estado.emit("ativo")

    @Slot(str)
    def _captura_erro(self, erro):
        if self._audio_monitorando:
            self.audio_estado.emit(erro)

    @Slot(object)
    def _niveis_captura(self, dados):
        if not (self._audio_monitorando or self._midia_visualizando):
            return
        agora = time.monotonic()
        if agora - self._ultimo_nivel_emitido < NIVEIS_MIN_INTERVALO_S:
            return
        self._ultimo_nivel_emitido = agora
        self.niveis.emit(json.dumps(dados))

    def _sincronizar_captura(self):
        precisa = self._audio_monitorando or self._midia_visualizando
        if precisa and self._captura is None:
            if self._capturas_parando or self._fechando:
                return
            captura = CapturaLoopback(self)
            self._captura = captura
            captura.monitorar = True
            captura.niveis.connect(self._niveis_captura)
            captura.conectado.connect(self._captura_conectada_slot)
            captura.erro.connect(self._captura_erro)
            captura.finished.connect(self._captura_terminou)
            self._captura_conectada = False
            captura.start()
            if self._audio_monitorando:
                self.audio_estado.emit("conectando")
        elif self._captura is not None:
            if not precisa:
                captura, self._captura = self._captura, None
                self._captura_conectada = False
                if captura.isRunning():
                    self._capturas_parando.append(captura)
                    captura.requestInterruption()
                else:
                    self._captura_finalizada(captura)

    @Slot()
    def _captura_terminou(self):
        captura = self.sender()
        if self._audio_monitorando:
            self.audio_estado.emit("parado")
        if captura is not None:
            self._captura_finalizada(captura)
            captura.deleteLater()

    def _captura_finalizada(self, captura):
        if captura in self._capturas_parando:
            self._capturas_parando.remove(captura)
        if self._captura is captura:
            self._captura = None
            self._captura_conectada = False
        if not self._fechando and (self._audio_monitorando or self._midia_visualizando):
            self._sincronizar_captura()

    @Slot(str)
    def midia_comando(self, comando):
        """Envia transporte à sessão escolhida; mantém teclas globais para volume/fallback."""
        if comando not in midia.TECLAS:
            return
        if comando not in {"tocar_pausar", "proxima", "anterior"}:
            midia.executar(comando)
            return
        worker = ComandoMidia(comando, self, self._midia_app_preferido)
        self._comandos_midia.append(worker)
        worker.resultado.connect(
            lambda aceito, acao=comando: midia.executar(acao) if aceito is None else None)
        worker.finished.connect(lambda worker=worker: self._remover_comando_midia(worker))
        worker.start()

    def _remover_comando_midia(self, worker):
        if worker in self._comandos_midia:
            self._comandos_midia.remove(worker)

    @Slot(str)
    def midia_selecionar(self, app):
        """O cartão mostra só o Spotify; o seletor de player foi removido."""
        if app == "Spotify":
            self._midia_app_preferido = app
            self._pedir_midia()

    @Slot(str, float, str)
    def midia_volume(self, app, valor, pedido):
        """Altera somente a sessão de áudio Spotify/Chrome, sem tocar no volume mestre."""
        pedido = str(pedido or "")[:40]
        try:
            valor = float(valor)
        except (TypeError, ValueError):
            self.midia_volume_resultado.emit(pedido, False)
            return
        if app != "Spotify" or not math.isfinite(valor) or not 0 <= valor <= 1:
            self.midia_volume_resultado.emit(pedido, False)
            return
        worker = AjustadorVolume(app, valor, pedido, self)
        self._ajustadores_volume.append(worker)
        worker.resultado.connect(self.midia_volume_resultado)
        worker.finished.connect(lambda worker=worker: self._remover_ajustador_volume(worker))
        worker.start()

    def _remover_ajustador_volume(self, worker):
        if worker in self._ajustadores_volume:
            self._ajustadores_volume.remove(worker)

    @Slot(float, str)
    def midia_buscar(self, segundos, pedido):
        """Busca em segundo plano; o player pode rejeitar a operação e manter a barra informativa."""
        pedido = str(pedido or "")[:40]
        try:
            segundos = float(segundos)
        except (TypeError, ValueError):
            self.midia_seek_resultado.emit(pedido, False)
            return
        if not math.isfinite(segundos) or segundos < 0 or segundos > 86_400:
            self.midia_seek_resultado.emit(pedido, False)
            return
        buscador = BuscadorPosicao(segundos, self, self._midia_app_preferido)
        self._buscadores_midia.append(buscador)
        buscador.resultado.connect(lambda aceito, pedido=pedido:
                                   self.midia_seek_resultado.emit(pedido, bool(aceito)))
        buscador.finished.connect(lambda buscador=buscador: self._remover_buscador_midia(buscador))
        buscador.start()

    def _remover_buscador_midia(self, buscador):
        if buscador in self._buscadores_midia:
            self._buscadores_midia.remove(buscador)

    # ----- estado do backend (somente leitura) -----
    def snapshot(self, logs=True):
        drives = getattr(self.app, "drives", None)
        estado = getattr(self.app, "pet_state", None)
        emocao = getattr(estado, "emotion", None)
        taxas = getattr(getattr(estado, "tone", None), "r", {})
        valores = taxas.values() if isinstance(taxas, dict) else (taxas if isinstance(taxas, (list, tuple)) else [])
        atividade = max((_percentual(v) for v in valores if isinstance(v, (int, float))), default=0)
        # No modo solo, a residência na ilha mantém a aparência de sono mesmo com energia cheia.
        emocao_chave = str(emocao or "observando")[:40]
        solo = bool(self.app.perms.get("ilha") and self.app.perms.get("ilha_solo"))
        solo_livre = bool(getattr(self.app, "_solo_livre", False))
        descansando = solo and not solo_livre
        emocao_visivel = "dormindo" if descansando else emocao_chave
        return {
            "pet": str(getattr(self.app, "nome", "Pestinha"))[:60],
            "emocao": str(EMOTION_NAMES.get(emocao_visivel, emocao_visivel))[:40],
            "emocao_chave": emocao_visivel,
            "energia": _percentual(getattr(drives, "energy", 0.0)),
            "estimulacao": _percentual(getattr(drives, "stimulation", 0.0)),
            "insatisfacao": _percentual(getattr(getattr(self.app, "protest", None), "grievance", 0.0)),
            "atividade": atividade,
            "carinho": bool(getattr(estado, "feliz_fechado", lambda *a: False)()) if estado else False,
            "solo": solo,
            "solo_livre": solo_livre,
            "ilha_mascote": bool(self.app.perms.get("ilha_mascote", True)),
            "ilha_relogio": bool(self.app.perms.get("ilha_relogio", True)),
            "ilha_midia": bool(self.app.perms.get("ilha_midia", True)),
            "ilha_ocultar_sozinha": bool(self.app.perms.get("ilha_ocultar_sozinha", True)),
            "ilha_estilo": "compacta",   # a ilha grande foi aposentada: só existe a compacta
            "letras_online": bool(self.app.perms.get("letras_online", False)),
            "ilha_musica_auto": bool(self.app.perms.get("ilha_musica_auto", True)),
            "jorge_visao": bool(self.app.perms.get("jorge_visao", True)),
            "compacta_abas": self._abas_compacta(),
            "home_atalhos": self._atalhos_inicio(),
            "ativo": bool(self.app.perms.get("ativo", True)),
            "agente_niveis": str(self.app.perms.get("agente_niveis", "") or "")[:4000],
            "provedor_llm": (self.app.perms.get("provedor_llm")
                             if self.app.perms.get("provedor_llm") in PROVEDORES_LLM
                             else "glm"),
            "whatsapp_transporte": ("web" if self.app.perms.get("whatsapp_transporte") == "web" else "desktop"),
            "whatsapp_voz_confirma": bool(self.app.perms.get("whatsapp_voz_confirma")),
            "whatsapp_canal": bool(self.app.perms.get("whatsapp_canal")),
            "whatsapp_chats": str(self.app.perms.get("whatsapp_chats") or "")[:200],
            "telegram_ativo": bool(self.app.perms.get("telegram_ativo")),
            "telegram_token_set": bool(str(self.app.perms.get("telegram_token") or "").strip()),
            "telegram_chats": str(self.app.perms.get("telegram_chats") or "")[:200],
            "piloto": bool(self.app.perms.get("piloto")),
            "piloto_ativo": self._piloto is not None and self._piloto.is_alive(),
            "vozid": bool(self.app.perms.get("vozid")),
            "vozid_enrolado": bool(self.app.perms.get("vozid"))
                and vozid_mod.enrolado(self._vozid_arquivo()),
            "canais_online": sorted(self._canais),
            "dock_ativo": bool(self.app.perms.get("dock_ativo")),
            "dock_posicao": (self.app.perms.get("dock_posicao")
                             if self.app.perms.get("dock_posicao") in DOCK_POSICOES_HUB else "rodape"),
            "dock_esconder_taskbar": bool(self.app.perms.get("dock_esconder_taskbar")),
            "dock_zoom": bool(self.app.perms.get("dock_zoom", True)),
            "dock_widgets": bool(self.app.perms.get("dock_widgets", True)),
            "dock_fixados": _dock_fixados_estado(self.app.perms.get("dock_fixados")),
            "glm_api_key_set": bool(str(self.app.perms.get("glm_api_key") or "").strip()),
            "glm_modelo": str(self.app.perms.get("glm_modelo") or "glm-4.7-flash")[:80],
            "glm_visao": str(self.app.perms.get("glm_visao") or "glm-4.6v-flash")[:80],
            "openrouter_key_set": bool(str(self.app.perms.get("openrouter_key") or "").strip()),
            "openrouter_modelo": str(self.app.perms.get("openrouter_modelo") or "")[:120],
            "openrouter_visao": str(self.app.perms.get("openrouter_visao") or "")[:120],
            "nvidia_key_set": bool(str(self.app.perms.get("nvidia_key") or "").strip()),
            "nvidia_modelo": str(self.app.perms.get("nvidia_modelo") or "")[:120],
            "clima_cidade": str(self.app.perms.get("clima_cidade") or "")[:80],
            "inicio_windows": self._inicio_windows(),
            "pet_escolhido": str(self.app.perms.get("pet", "bryan"))[:40],
            "pets": self._pets(),
            "fotos": bool(self.app.perms.get("fotos", False)),
            "memes": bool(self.app.perms.get("memes", True)),
            "bilhetes": bool(self.app.perms.get("bilhetes", True)),
            "cutucar": bool(self.app.perms.get("cutucar", True)),
            "permissao_carinho": bool(self.app.perms.get("carinho", True)),
            "arrastar": bool(self.app.perms.get("arrastar", True)),
            "pousar_janelas": bool(self.app.perms.get("pousar_janelas", True)),
            "escuta_jorge": bool(self.app.perms.get("escuta_jorge", True)),
            "voz_conversa_continua": bool(self.app.perms.get("voz_conversa_continua")),
            "canais_info": self._canais_info,
            "node_instalado": bool(shutil.which("node")),
            "clipboard_historico": bool(self.app.perms.get("clipboard_historico", False)),
            "pet_mente": str(self.app.perms.get("pet_mente", "jorge"))[:40],
            "voz_modo": (self.app.perms.get("voz_modo")
                         if self.app.perms.get("voz_modo") in {"sistema", "tts", "llm"} else "sistema"),
            "ilha_solo": bool(self.app.perms.get("ilha_solo")),
            "pet_na_tela": bool(self.app.perms.get("pet_na_tela", True)),
            "lembrete_agua": bool(self.app.perms.get("lembrete_agua")),
            "lembrete_pausa": bool(self.app.perms.get("lembrete_pausa")),
            "lembrete_olhos": bool(self.app.perms.get("lembrete_olhos")),
            "segundo_celebro_pasta": str(self.app.perms.get("segundo_celebro_pasta") or ""),
            "bolinha": bool(self.app.perms.get("bolinha", True)),
            "fogos": bool(self.app.perms.get("fogos", True)),
            "tela_cheia": bool(self.app.perms.get("tela_cheia")),
            "rotina": bool(self.app.perms.get("rotina")),
            "segundo_celebro": bool(self.app.perms.get("segundo_celebro")),
            "modo_teste": bool(self.app.perms.get("modo_teste")),
            "mostrar_emocao": bool(self.app.perms.get("mostrar_emocao")),
            "narrador": bool(self.narrador_ligado),
            "mente": str((getattr(self.app, "mente", None) or {}).get("nome") or "")[:40]
                     if self.app.perms.get("mente_llm", True) else "",
            "mente_llm": bool(self.app.perms.get("mente_llm", True)),
            "pausado": bool(getattr(self.app, "paused", False)),
            "voz": bool(self.app.perms.get("voz")),
            "travessuras": bool(self.app.perms.get("travessuras")),
            "ia_arquivos": bool(self.app.perms.get("ia_arquivos", True)),
            "offline": self.offline,
            "processando": atividade >= 60,
            "logs": [str(linha)[:300] for linha in log_module.recent(40)] if logs else None,
        }

    def _inicio_windows(self):
        if not plataforma.TEM_INICIO_AUTOMATICO:
            return False
        try:
            return bool(plataforma.inicia_com_sistema())
        except Exception:
            return False

    def _pets(self):
        try:
            return [{"id": pet_id, "nome": str(config.load_pet(self.app.paths, pet_id)["nome"])[:40]}
                    for pet_id in config.list_pets(self.app.paths)]
        except Exception:      # a lista de personagens não pode derrubar o envio do estado
            return []

    def _emitir_estado(self):
        try:
            self._contador += 1
            dados = self.snapshot(logs=self._contador % LOGS_A_CADA == 0)
            self.estado.emit(json.dumps(dados, ensure_ascii=False))
            if self.narrador_ligado and self.narrador_auto:
                fala = self._narrador.observar(dados, time.monotonic())
                if fala:
                    self.aviso.emit(json.dumps(fala, ensure_ascii=False))
        except Exception as error:  # dado corrompido no backend não derruba a ilha
            log_module.log(f"[ilha-web] estado indisponível: {error}")

    @Slot(str)
    def registrar_lag(self, texto):
        """Quadro lento medido pela própria página (com o script que o causou). Só vai para o log,
        no máximo 1 por segundo e 60 por sessão."""
        agora = time.monotonic()
        if self._lag_relatos >= 60 or agora - self._lag_ultimo < 1.0:
            return
        self._lag_relatos += 1
        self._lag_ultimo = agora
        log_module.log(f"[lag-pagina] {str(texto)[:700]}")

    @Slot(result=str)
    def obter_estado(self):
        return json.dumps(self.snapshot(), ensure_ascii=False)

    @Slot(result=str)
    def mente_dados(self):
        """Nome + aparência da mente (o Núcleo), para o mini-mascote e o rótulo no chat."""
        mente = getattr(self.app, "mente", None) or {}
        return json.dumps({"nome": str(mente.get("nome") or "Núcleo")[:40],
                           "aparencia": mente.get("aparencia") or {}}, ensure_ascii=False)

    # ----- ações permitidas -----
    @Slot(str, bool)
    def acao(self, nome, valor):
        """Executa uma ação da lista permitida; nomes desconhecidos são ignorados."""
        if nome == "pausa":
            self.app.toggle_pause()
        elif nome == "concentracion" and bool(self.app.paused) != bool(valor):
            self.app.toggle_pause()
        elif nome == "voz":
            self.app.apply_perms({"voz": not self.app.perms.get("voz")})
        elif nome == "travessuras":
            self.app.apply_perms({"travessuras": not self.app.perms.get("travessuras")})
        elif nome == "solo":
            self.app.apply_perms({"ilha_solo": not self.app.perms.get("ilha_solo")})
        elif nome in APARENCIA_ILHA:
            self.app.apply_perms({nome: bool(valor)})
            if nome == "letras_online":
                self._letras_online_pedida = ""
                self._letras_online_cache = None
                self._reemitir_midia()
        elif nome == "ilha_compacta":
            self.app.apply_perms({"ilha_estilo": "compacta"})   # estilo único: sempre compacta
        elif nome == "limpar_tela":
            self.ocultar.emit()
        elif nome == "mente":
            self.app.apply_perms({"mente_llm": not self.app.perms.get("mente_llm", True)})
        elif nome == "arquivos":
            self.app.apply_perms({"ia_arquivos": not self.app.perms.get("ia_arquivos", True)})
        elif nome == "avion":
            self.offline = bool(valor)
            if self.offline:
                self._ollama.cancel_chat()
        self._emitir_estado()

    def _abas_compacta(self):
        salvas = str(self.app.perms.get("compacta_abas", "") or "")
        escolhidas = salvas.split(",")
        antigas = {"musica", "busca", "ia", "calendario", "notas", "prateleira", "wallpapers",
                   "clipboard", "controles", "tempo", "tarefas"}
        if set(escolhidas) == antigas:
            escolhidas.extend(("ferramentas", "notificacoes"))
        if set(escolhidas) == set(ABAS_COMPACTA) - {"chat"}:
            escolhidas.append("chat")      # migração: quem tinha todas ganha a aba do chat
        return [aba for aba in ABAS_COMPACTA if aba in escolhidas]

    def _atalhos_inicio(self):
        salvas = str(self.app.perms.get("home_atalhos", "") or "")
        return [atalho for atalho in ATALHOS_INICIO if atalho in salvas.split(",")]

    @Slot(result=str)
    def agente_historico(self):
        """Auditoria das ações do Núcleo e os pedidos que ele não soube fazer."""
        return json.dumps({"feito": self._auditoria[-40:],
                           "pedidos": [{"indice": i, "pedido": p}
                                       for i, p in enumerate(self._pedidos_nao_atendidos)]},
                          ensure_ascii=False)

    @Slot(int)
    def agente_descartar_pedido(self, indice):
        """Remove um pedido anotado da fila (botão Descartar no Hub)."""
        if 0 <= indice < len(self._pedidos_nao_atendidos):
            self._pedidos_nao_atendidos.pop(indice)

    @Slot(result=str)
    def agente_ferramentas(self):
        """Lista as ferramentas do agente com descrição e nível de permissão, para o Hub."""
        registro = construir_registro_completo(self, executor=lambda cfg: None, niveis=self._niveis_agente())
        return json.dumps([{"nome": nome, "descricao": registro.obter(nome)["descricao"],
                            "nivel": registro.obter(nome)["nivel"]} for nome in registro.nomes()],
                          ensure_ascii=False)

    @Slot(str, str)
    def hub_definir(self, chave, valor):
        """Liga/desliga uma função pelo painel-hub; só as chaves de HUB_CHAVES são aceitas."""
        if chave not in HUB_CHAVES:
            return
        if chave == "compacta_abas":
            escolhidas = [aba for aba in ABAS_COMPACTA if aba in str(valor).split(",")]
            self.app.apply_perms({"compacta_abas": ",".join(escolhidas)})
        elif chave == "home_atalhos":
            escolhidos = [atalho for atalho in ATALHOS_INICIO if atalho in str(valor).split(",")]
            self.app.apply_perms({"home_atalhos": ",".join(escolhidos)})
        elif chave == "agente_niveis":
            validos = construir_registro_completo(self, executor=lambda cfg: None).nomes()
            dados = json.loads(str(valor)) if str(valor).strip() else {}
            limpos = {k: v for k, v in dados.items() if k in validos and v in NIVEIS_AGENTE} if isinstance(dados, dict) else {}
            self.app.apply_perms({"agente_niveis": json.dumps(limpos, ensure_ascii=False)})
        elif chave == "provedor_llm":
            provedor = str(valor) if str(valor) in PROVEDORES_LLM else "glm"
            self.app.apply_perms({"provedor_llm": provedor})
        elif chave == "whatsapp_transporte":
            transporte = str(valor) if str(valor) in {"desktop", "web"} else "desktop"
            self.app.apply_perms({"whatsapp_transporte": transporte})
        elif chave == "dock_posicao":
            posicao = str(valor) if str(valor) in DOCK_POSICOES_HUB else "rodape"
            self.app.apply_perms({"dock_posicao": posicao})
        elif chave == "dock_fixados":
            try:
                fixados = [f for f in json.loads(str(valor) or "[]")
                           if isinstance(f, dict) and f.get("caminho")]
            except Exception:
                fixados = []
            self.app.apply_perms({"dock_fixados": json.dumps(fixados, ensure_ascii=False)})
        elif chave == "glm_modelo":
            from ..mind.glm import MODELOS_TEXTO
            modelo = str(valor).strip().casefold()
            if modelo in MODELOS_TEXTO:
                self.app.apply_perms({"glm_modelo": modelo})
        elif chave == "glm_visao":
            from ..mind.glm import MODELO_VISAO
            if str(valor).strip().casefold() == MODELO_VISAO:
                self.app.apply_perms({"glm_visao": MODELO_VISAO})
        elif chave in {"glm_api_key", "openrouter_key", "nvidia_key"}:
            self.app.apply_perms({chave: str(valor)[:300]})
        elif chave == "nvidia_modelo":
            modelo = str(valor).strip()[:200]
            if modelo:
                self.app.apply_perms({"nvidia_modelo": modelo})
        elif chave in {"openrouter_modelo", "openrouter_visao"}:
            from ..mind.nuvem import modelo_gratuito
            modelo = str(valor).strip()[:200]
            if chave == "openrouter_visao" and not modelo:
                self.app.apply_perms({"openrouter_visao": ""})
            elif modelo and modelo_gratuito(modelo):
                self.app.apply_perms({chave: modelo})
            elif chave == "openrouter_modelo":
                self.app.apply_perms({"openrouter_modelo": "openrouter/free"})
        elif chave == "clima_cidade":
            self.app.apply_perms({"clima_cidade": str(valor).strip()[:80]})
        elif chave in {"telegram_token", "telegram_chats", "whatsapp_chats"}:
            self.app.apply_perms({chave: str(valor).strip()[:300]})
        elif chave == "ilha_estilo":
            self.app.apply_perms({"ilha_estilo": "compacta"})   # estilo único: sempre compacta
        elif chave == "pet":
            if str(valor) in config.list_pets(self.app.paths):
                self.app.apply_perms({"pet": str(valor)})
        elif chave == "pet_mente":
            if str(valor) in config.list_pets(self.app.paths):
                self.app.apply_perms({"pet_mente": str(valor)})
                recarregar = getattr(self.app, "_carregar_mente", None)
                if recarregar:
                    self.app.mente = recarregar()
        elif chave == "voz_modo":
            modo = str(valor)
            if modo in {"sistema", "tts", "llm"}:
                self.app.apply_perms({"voz_modo": modo})
        elif chave == "pausado":
            if (str(valor).lower() in {"1", "true", "sim"}) != bool(getattr(self.app, "paused", False)):
                self.app.toggle_pause()
        elif chave == "offline":
            self.offline = str(valor).lower() in {"1", "true", "sim"}
            if self.offline:
                self._ollama.cancel_chat()
        elif chave == "narrador":
            self.narrador_ligado = str(valor).lower() in {"1", "true", "sim"}
        elif chave == "inicio_windows":
            plataforma.definir_inicio_com_sistema(str(valor).lower() in {"1", "true", "sim"})
        elif chave == "letras_online":
            self.app.apply_perms({"letras_online": str(valor).lower() in {"1", "true", "sim"}})
            self._letras_online_pedida = ""
            self._letras_online_cache = None
            self._reemitir_midia()
        else:
            self.app.apply_perms({chave: str(valor).lower() in {"1", "true", "sim"}})
        self._sincronizar_escuta()
        self._sincronizar_canais()
        self._emitir_estado()

    @Slot(str)
    def vista_mudou(self, vista):
        """A página avisa a vista aberta; a prateleira de arquivos só recebe arrastes na ilha compacta."""
        self.vista_atual = str(vista)[:20]

    @Slot(str)
    def painel(self, chave):
        if chave in PAINEIS:
            self.app.floats.toggle(chave)

    # ----- persistencia (layout, diagrama linear e grafo visual) -----
    def _arquivo(self, nome):
        return Path(self.app.paths.memory) / f"web_{nome}.json"

    def _grafo_ou_apps(self, nome):
        """Diagramas (persona, automacao) e a lista de apps permitidos: objetos que se salvam e carregam por nome."""
        if nome == "automacao_apps":
            return self.app.automacao_apps
        return self.app.grafos.get(nome)

    @Slot(str, str, str)
    def salvar_grafo(self, nome, origem, dados):
        """Grava um diagrama (ou os apps) e avisa as outras telas; `origem` identifica quem salvou."""
        alvo = self._grafo_ou_apps(nome)
        if alvo is None or not isinstance(dados, str) or len(dados) > LIMITE_PERSISTENCIA:
            return
        try:
            alvo.definir(json.loads(dados), salvar=True)
        except ValueError:
            log_module.log(f"[{nome}] JSON inválido recebido da interface")
            return
        atual = {"apps": alvo.itens} if nome == "automacao_apps" else alvo.grafo
        self.grafo_mudou.emit(nome, str(origem)[:40], json.dumps(atual, ensure_ascii=False))

    @Slot(str, str)
    def salvar(self, nome, dados):
        if self._grafo_ou_apps(nome) is not None:
            return self.salvar_grafo(nome, "", dados)
        if nome not in PERSISTIVEIS or not isinstance(dados, str) or len(dados) > LIMITE_PERSISTENCIA:
            return
        try:
            json.loads(dados)
            self._arquivo(nome).write_text(dados, encoding="utf-8")
        except (ValueError, OSError) as error:
            log_module.log(f"[ilha-web] não salvou {nome}: {error}")

    @Slot(str, result=str)
    def carregar(self, nome):
        alvo = self._grafo_ou_apps(nome)
        if alvo is not None:
            return json.dumps(alvo.exportar(), ensure_ascii=False)
        if nome not in PERSISTIVEIS:
            return ""
        try:
            texto = self._arquivo(nome).read_text(encoding="utf-8")
            json.loads(texto)
            return texto
        except (OSError, ValueError):
            return ""

    @Slot(str, str, str, str)
    def testar_grafo(self, tipo, evento, texto, dados):
        alvo = self.app.grafos.get(tipo)
        if alvo is None or evento not in alvo.spec.gatilhos or not isinstance(dados, str) or len(dados) > LIMITE_PERSISTENCIA:
            return
        try:
            self.salvar_grafo(tipo, "teste", dados)
            self.app.testar_grafo(tipo, evento, str(texto)[:2_000])
        except ValueError as error:
            log_module.log(f"[{tipo}] não foi possível testar: {error}")

    @Slot(str)
    def abrir_editor(self, tipo):
        if tipo in self.app.grafos:
            self.janela_pedida.emit(tipo)

    @Slot()
    def abrir_hub(self):
        """A ilha pede o Hub: a janela própria (web_island.abrir_hub) é quem abre."""
        self.hub_pedido.emit()

    @Slot(str)
    def abrir_hub_em(self, grupo):
        """Abre o Hub já numa aba (ex.: 'canais', pelo menu do chat)."""
        self.hub_grupo = str(grupo) if str(grupo).isalnum() else ""
        self.hub_pedido.emit()

    @Slot(str)
    def abrir_vista(self, vista):
        """A janela do Hub pede para a ilha abrir uma vista (ex.: 'chat', 'compacto')."""
        janela = self.parent()
        if janela is not None and hasattr(janela, "view"):
            janela.view.page().runJavaScript(
                f"window.nucleoIlha && window.nucleoIlha.abrirVista({json.dumps(str(vista)[:20])})")

    @Slot()
    def escolher_vault(self):
        """Pasta do vault do Obsidian escolhida no Hub; já grava as primeiras notas nela."""
        from PySide6.QtWidgets import QFileDialog
        pasta = QFileDialog.getExistingDirectory(
            None, "Pasta do vault do Obsidian", str(self.app.perms.get("segundo_celebro_pasta") or ""))
        if not pasta:
            return
        self.app.apply_perms({"segundo_celebro_pasta": pasta, "segundo_celebro": True})
        gravar = getattr(self.app, "_salvar_segundo_cerebro", None)
        if gravar:
            self.app.cerebro2.registrar("o segundo cérebro foi ligado")
            gravar()
        self._aviso_jorge("Segundo cérebro ligado nessa pasta.", tom="calmo", falar=False)

    def _tick_bem_estar(self):
        ocioso = senses.get_idle_seconds()
        for texto in self._pausas.tick(time.monotonic(), ocioso, self.app.perms):
            self._aviso_jorge(texto, tom="calmo", falar=False)

    @Slot(str, str)
    def explicar_no_chat(self, pergunta, resposta):
        """'Pergunte ao Núcleo' no Hub: abre o chat com a resposta pronta, sem chamar o modelo."""
        self.abrir_vista("chat")
        for papel, texto in (("user", pergunta[:200]), ("assistant", resposta[:2000])):
            self.chat_voz.emit(json.dumps({"role": papel, "texto": texto, "linhas": True}, ensure_ascii=False))

    @Slot(str)
    def pedir_aba(self, aba):
        """A janela do Hub pede uma aba da ilha compacta; a ilha escuta `abrir_aba`."""
        self.abrir_aba.emit(str(aba)[:30])

    def _receber_amostras(self, dados):
        """Amostras da fala chegam antes do texto; o próximo comando consumido as usa no Voice ID."""
        self._vozid_amostras = dados

    def _vozid_arquivo(self):
        return Path(self.app.paths.memory) / "vozid.json"

    def _vozid_porta(self):
        """True se a fala pode seguir; False quando foi consumida pelo aprendizado ou barrada."""
        amostras, self._vozid_amostras = self._vozid_amostras, None
        if self._vozid_capturando is not None:
            self._vozid_alimentar(amostras)
            return False
        if not self.app.perms.get("vozid") or not vozid_mod.enrolado(self._vozid_arquivo()):
            return True
        if amostras is None:
            return True                 # fala sem amostras (botão do chat): não dá para medir
        score, ok = vozid_mod.verificar(self._vozid_arquivo(), amostras)
        if ok:
            return True
        if time.monotonic() - self._vozid_avisou > 60:
            self._vozid_avisou = time.monotonic()
            self._aviso_jorge("Voz não reconhecida — comando ignorado.", tom="alerta", falar=False)
        log_module.log(f"[vozid] voz estranha barrada (score {score:.2f})" if score is not None
                       else "[vozid] fala curta demais para medir")
        return False

    VOZID_FRASES = 3

    def _vozid_comecar(self):
        self._vozid_capturando = []
        self._aviso_jorge(f"Vou aprender sua voz: fala {self.VOZID_FRASES} frases quaisquer, uma por vez.")

    def _vozid_alimentar(self, amostras):
        if amostras is None or not vozid_mod.aprender(self._vozid_arquivo(), amostras):
            return self._aviso_jorge("Não consegui medir essa fala. Fala mais uma frase qualquer.")
        self._vozid_capturando.append(1)
        n = len(self._vozid_capturando)
        if n < self.VOZID_FRASES:
            return self._aviso_jorge(f"Guardei {n} de {self.VOZID_FRASES}. Fala mais uma frase qualquer.")
        self._vozid_capturando = None
        self.app.apply_perms({"vozid": True})
        self._aviso_jorge("Pronto, aprendi sua voz — só você me acorda agora. 'Esquece minha voz' desfaz.")

    def _vozid_esquecer(self):
        self._vozid_capturando = None
        vozid_mod.esquecer(self._vozid_arquivo())
        self.app.apply_perms({"vozid": False})
        self._aviso_jorge("Esqueci sua voz — qualquer voz me acorda de novo.")

    def _voz_para_automacao(self, texto):
        if not self._vozid_porta():
            return
        self.app.disparar_automacao("voz", texto)
        comando = extrair_comando(texto)
        if comando:
            self._remoto = None          # você falou no PC: a resposta não vai para o canal remoto
            self._executar_comando_voz(comando)

    def _modo_jorge_ativo(self, agora=None):
        agora = time.monotonic() if agora is None else agora
        return bool(self._sessao_tarefa or agora < self._conversa_ate or agora < self._armado_ate
                    or self._turno_voz or agora < self._falando_ate)

    def _humor_jorge(self, agora=None):
        agora = time.monotonic() if agora is None else agora
        if agora < self._erro_ate:
            return "erro"
        if agora < self._falando_ate:
            return "falando"
        if self._turno_voz:
            return "pensando"
        if agora < self._ouvindo_ate or agora < self._armado_ate:
            return "escutando"
        if self._modo_jorge_ativo(agora):
            return "conversa"
        return "ocioso"

    def _voz_atividade(self, s):
        """Marca a janela real de reprodução do Núcleo: 'falando' começa no play e 'parada'
        abre só a cauda de eco — o freio de fala não depende mais só da estimativa."""
        if s == "falando":
            self._voz_tocando = True
        elif s == "parada":
            self._voz_tocando = False
            self._eco_ate = time.monotonic() + ECO_S

    def _jorge_audivel(self, agora=None):
        """Voz do Núcleo audível no PC: reprodução real em curso, a estimativa da síntese
        que ainda não começou a tocar, ou a cauda de eco logo depois do fim do áudio."""
        agora = time.monotonic() if agora is None else agora
        return bool(self._voz_tocando or agora < self._falando_ate or agora < self._eco_ate)

    def _provavel_eco(self, texto):
        """A transcrição repete (inteira ou um trecho) o que o Núcleo acabou de falar."""
        falado = normalizado(self._ultimo_aviso_txt)
        t = normalizado(texto)
        return bool(t and falado and len(t) > 2 and (t in falado or falado.startswith(t) or t.startswith(falado)))

    def _emitir_modo_jorge(self):
        if self._turno_voz and time.monotonic() - self._turno_voz_desde > TURNO_VOZ_MAX_S:
            self._voz_erro("resposta de voz sem fim por mais de %d s; turno liberado" % TURNO_VOZ_MAX_S)
        ativo = self._modo_jorge_ativo()
        if ativo != self._modo_jorge_ultimo:
            self._modo_jorge_ultimo = ativo
            self.modo_jorge.emit(ativo)
        humor = self._humor_jorge()
        if humor != self._humor_ultimo:
            self._humor_ultimo = humor
            self.jorge_humor.emit(humor)

    def _ouvir_fala(self, texto):
        """Cada fala da escuta contínua: com "Ok Nucleo" age; sem a palavra, só segue uma conversa aberta."""
        if not self._vozid_porta():
            return
        agora = time.monotonic()
        ao_chat = extrair_comando(texto, ENDERECOS_CHAT)
        if ao_chat is not None:
            return self._falar_com_devin(ao_chat, agora)
        comando = extrair_comando(texto)
        if self._dormindo and comando is not None and eh_acordar(comando):
            self._dormindo = False
            return self._aviso_jorge("Acordei! Pode falar.")
        if comando is None:
            # dormindo: ignora a conversa ambiente; o reconhecedor inventa frases da respiração
            if self._dormindo or eh_ruido(texto):
                return None
            if self._modo_piloto and (eh_piloto_parar(texto) or normalizado(texto) in PARAR_CURTO):
                return self._ordem_piloto(texto)      # parar não espera ele terminar de falar
            if self._voz_tocando:
                return None            # alto-falante ocupado: qualquer fala transcrita é o eco do Núcleo
            if self._jorge_audivel(agora) and self._provavel_eco(texto):
                return None            # janela estimada/cauda: só descarta o que repete a fala dele
            if agora < self._armado_chat_ate:
                return self._falar_com_devin(texto, agora)
            if self._modo_piloto:
                if agora < self._eco_ate:
                    return None        # a transcrição do que ele acabou de falar chega atrasada e torta
                return self._ordem_piloto(texto)
            if agora < self._armado_ate:
                self._armado_ate = 0.0
                self._remoto = None
                self.app.disparar_automacao("voz", texto)
                return self._executar_comando_voz(texto)
            # fala sem "Ok Núcleo" só vale com a conversa contínua ligada: senão TV, música e
            # conversa ao redor viravam pergunta, e cada resposta reabria a janela
            if self.app.perms.get("voz_conversa_continua") and (self._sessao_tarefa or agora < self._conversa_ate):
                self._remoto = None
                return self._perguntar_jorge(texto)
            return None
        self._armado_ate = self._armado_chat_ate = 0.0
        self._remoto = None
        self._ouvindo_ate = agora + 3.0   # "Ok Núcleo" ouvido: o Núcleo entra em modo escuta
        self.app.disparar_automacao("voz", texto)
        if self._turno_voz or self._jorge_audivel(agora):
            # "Ok Núcleo" no meio da resposta: você interrompeu — a resposta para e o pedido novo manda
            self.parar_audio()
            self._ollama_voz.cancel_chat()
            self._turno_voz = None
            self._voz_resposta = ""
            self._falando_ate = 0.0
        if eh_descanso(comando):
            return self._dormir_jorge()
        if not comando:
            self._armado_ate = agora + ARMADO_S
            return self._aviso_jorge("Pode falar.")
        nome = nome_arquivo_pedido(comando)
        if nome:
            return self._ler_arquivo_voz(nome)
        if eh_tarefa(comando):
            self._sessao_tarefa = True
            return self._perguntar_jorge(comando)
        self._executar_comando_voz(comando)

    def _falar_com_devin(self, pedido, agora):
        """"Ok chat": o que se fala vai para o agente Devin, qualquer que seja o modelo do chat."""
        self._armado_ate = 0.0
        self._remoto = None
        self._ouvindo_ate = agora + 3.0
        if self._jorge_audivel(agora):
            self.parar_audio()
            self._falando_ate = 0.0
        if not pedido.strip():
            self._armado_chat_ate = agora + ARMADO_S
            return self._aviso_jorge("Pode falar.")
        self._armado_chat_ate = 0.0
        self.mostrar_chat.emit()
        self.devin_voz.emit(pedido.strip())

    @Slot(str)
    def enviar_devin(self, texto):
        """Mensagem da página destinada ao Devin, mesmo com outro modelo escolhido."""
        if self.offline:
            self.erro.emit("Modo avião ativo: o chat local está desligado.")
            return self.chat_fim.emit()
        self._enviar_chat_devin(str(texto))

    def _ler_arquivo_voz(self, nome):
        caminho = buscar_arquivo(nome, pastas_padrao())
        if caminho is None:
            return self._aviso_jorge(f"Não achei um arquivo de texto chamado {nome}.", tom="alerta")
        texto = ler_texto(caminho)
        if texto is None:
            return self._aviso_jorge("Esse arquivo não é de texto.", tom="alerta")
        self._sessao_tarefa = True
        conteudo = 'Arquivo "' + caminho.name + '":\n```\n' + texto + '\n```\nResponda com base neste arquivo.'
        return self._perguntar_jorge(conteudo, exibido=f"Li o arquivo {caminho.name}.")

    def _dormir_jorge(self):
        if self._modo_piloto:
            self._piloto_parar()
        self._sessao_tarefa = False
        self._conversa_ate = 0.0
        self._historico_voz = []
        self._turno_voz = None
        self._dormindo = True
        self._aviso_jorge("Tá bom, fico quieto. Para eu voltar, fala 'Ok Núcleo, acorda'.")

    def _sincronizar_escuta(self):
        """Liga a escuta contínua se a permissão estiver ligada e o botão de voz não estiver em uso."""
        ouvindo_pelo_botao = getattr(self, "_ouvinte", None) is not None and self._ouvinte.isRunning()
        querida = (bool(self.app.perms.get("escuta_jorge", True)) and not self._fechando
                   and not ouvindo_pelo_botao and ouvir_mod.pronto())
        ativa = self._escuta is not None and self._escuta.isRunning()
        if querida and not ativa:
            self._escuta = ouvir_mod.EscutaContinua(self)
            self._escuta.amostras.connect(self._receber_amostras)
            self._escuta.fala.connect(self._ouvir_fala)
            self._escuta.erro.connect(self.erro)
            self._escuta.nivel.connect(self.voz_nivel)
            self._escuta.start()
        elif not querida and ativa:
            self._escuta.requestInterruption()

    def _executar_comando_voz(self, comando):
        """"Ok Nucleo": confirmação pendente, pergunta para o Núcleo, ou ação do catálogo (criando o nó)."""
        if self._whatsapp_escolha_pendente:
            if normalizado(comando) in {"cancela", "cancelar", "cancela envio", "nao", "nao enviar"}:
                self._whatsapp_escolha_pendente = None
                self._timer_whatsapp.stop()
                return self._aviso_jorge("Busca de contato cancelada. Nada foi enviado.")
            selecionado = normalizado(comando)
            for indice, nome in enumerate(self._whatsapp_escolha_pendente["opcoes"]):
                if selecionado == normalizado(nome):
                    return self.selecionar_contato_whatsapp(self._whatsapp_escolha_pendente["token"], indice)
            self._whatsapp_escolha_pendente = None
            self._timer_whatsapp.stop()
        if self._whatsapp_preparando and pc.pedido_whatsapp(comando) is None:
            # Uma nova intenção invalida o resultado atrasado da busca; ele nunca pode abrir confirmação antiga.
            self._whatsapp_operacao += 1
            self._whatsapp_preparando = False
        if self._whatsapp_pendente:
            if eh_confirmacao(comando):
                if self.app.perms.get("whatsapp_voz_confirma"):
                    return self.confirmar_voz(True)
                return self._aviso_jorge("A prévia está no chat. Clique em Confirmar no balão para enviar.")
            if normalizado(comando) in {"cancela", "cancelar", "cancela envio", "nao", "nao enviar"}:
                return self.confirmar_voz(False)
            # Uma nova intenção substitui a prévia antiga; o rascunho fica no WhatsApp, sem envio.
            self._whatsapp_pendente = None
            self._timer_whatsapp.stop()
        if eh_piloto_parar(comando):
            return self._aviso_jorge(self._piloto_parar())
        objetivo = pedido_modo_piloto(comando)
        if objetivo is not None and self._remoto is None:      # o modo ouve o microfone do PC
            return self._entrar_modo_piloto(objetivo)
        objetivo = objetivo_piloto(comando)
        if objetivo is not None:
            return self._aviso_jorge(self._iniciar_piloto(objetivo))
        pedido = pedido_vozid(comando)
        if pedido == "aprender":
            return self._vozid_comecar()
        if pedido == "esquecer":
            return self._vozid_esquecer()
        if eh_confirmacao(comando):
            if self._plano_pendente:
                return self._continuar_plano(True)
            if not self._pendente_voz:
                return self._aviso_jorge("Não há nada para confirmar.")
            acao, pedido = self._pendente_voz
            self._pendente_voz = None
            return self._agir_voz(acao, pedido)
        zap = pc.pedido_whatsapp(comando)
        if zap is not None:
            return self._pedir_whatsapp(zap)
        acao = acao_para(comando)
        if (eh_consulta_ferramenta(comando) or ferramenta_direta(comando)) and acao is None:
            return self._pedir_plano(comando, de_pergunta=True)
        if eh_pergunta(comando) and (acao is None or acao["acao"] not in PERGUNTA_ACOES):
            return self._perguntar_jorge(comando)
        if acao is not None and acao["acao"] in PERGUNTA_ACOES:
            return self._agir_voz(acao, comando)
        passos = passos_voz(comando)
        if len(passos) > 1:
            for passo in passos:
                self._executar_comando_voz(passo)
            return
        if acao is None and eh_pedido_de_acao(comando):
            return self._pedir_intencao(comando)
        if acao is None:
            return self._perguntar_jorge(comando)
        if acao.get("sensivel"):
            self._pendente_voz = (acao, comando)
            return self._aviso_jorge(pergunta_acao(acao), confirmar=True)
        self._agir_voz(acao, comando)

    @Slot()
    def dormir_chat(self):
        """Pedido de silêncio digitado no chat (a interface já respondeu): o Núcleo fica quieto."""
        self._dormir_jorge()

    @Slot()
    def parar_agente(self):
        """Esc duas vezes: para o plano em andamento e descarta a confirmação pendente."""
        parar_agente()
        self._piloto_parar()
        self._plano_pendente = None
        self._whatsapp_pendente = None
        self._whatsapp_escolha_pendente = None
        self._whatsapp_operacao += 1
        self._whatsapp_preparando = False
        self._timer_whatsapp.stop()
        self._aviso_jorge("Parei tudo.")

    @Slot(bool)
    def confirmar_voz(self, sim):
        """Botões Confirmar/Cancelar do balão: liberam ou descartam a ação sensível pendente."""
        if self._whatsapp_pendente:
            pendente, self._whatsapp_pendente = self._whatsapp_pendente, None
            self._timer_whatsapp.stop()
            if time.monotonic() >= pendente["expira"]:
                return self._aviso_jorge("A confirmação expirou. Nada foi enviado; o texto continua como rascunho.")
            if not sim:
                return self._aviso_jorge("Envio cancelado. O texto continua como rascunho no WhatsApp.")
            if pendente.get("transporte") == "web":
                if self.whatsapp_web is None:
                    return self._aviso_jorge("WhatsApp Web não está disponível neste modo da ilha.", tom="alerta")
                self._whatsapp_envio_operacao = self._whatsapp_operacao
                self.whatsapp_web.send_requested.emit(
                    self._whatsapp_envio_operacao, pendente["contato"], pendente["mensagem"])
                return
            from ..sense import whatsapp

            def enviar():
                resultado = whatsapp.enviar(pendente["contato"], pendente["mensagem"])
                self.whatsapp_envio_pronto.emit(json.dumps(resultado, ensure_ascii=False))

            threading.Thread(target=enviar, daemon=True, name="whatsapp-envio").start()
            return
        if self._plano_pendente:
            return self._continuar_plano(sim)
        if not self._pendente_voz:
            return
        acao, pedido = self._pendente_voz
        self._pendente_voz = None
        if sim:
            return self._agir_voz(acao, pedido)
        self._aviso_jorge("Cancelado.")

    @Slot()
    def conectar_whatsapp_web(self):
        """Abre o QR do WhatsApp Web apenas após solicitação explícita no menu."""
        if self.whatsapp_web is None:
            return self._aviso_jorge("WhatsApp Web requer a ilha em WebEngine.", tom="alerta")
        self.whatsapp_web_conectar.emit()
        self._aviso_jorge("Abra o QR e conecte em Aparelhos conectados no WhatsApp do celular.")

    def _pedir_whatsapp(self, pedido):
        """Resolve contato e prepara rascunho em background; a confirmação é sempre outra interação."""
        contato, mensagem = pedido.get("contato", "").strip(), pedido.get("mensagem", "").strip()
        if not contato or not mensagem:
            return self._aviso_jorge("Diga o contato e o texto completo da mensagem.")
        if self._whatsapp_preparando:
            return self._aviso_jorge("Ainda estou procurando o contato anterior. Aguarde um instante.")
        self._whatsapp_operacao += 1
        operacao = self._whatsapp_operacao
        self._whatsapp_pendente = None
        self._whatsapp_escolha_pendente = None
        self._pendente_voz = None
        self._plano_pendente = None
        self._whatsapp_preparando = True
        self._timer_whatsapp.stop()
        self._aviso_jorge(f"Procurando {contato} no WhatsApp…")

        if self.app.perms.get("whatsapp_transporte") == "web":
            if self.whatsapp_web is None:
                self._whatsapp_preparando = False
                return self._aviso_jorge("WhatsApp Web não está disponível neste modo da ilha.", tom="alerta")
            self.whatsapp_web.prepare_requested.emit(operacao, contato, mensagem)
            return

        def preparar():
            from ..sense import whatsapp
            try:
                resultado = whatsapp.preparar(contato, mensagem)
            except Exception:
                resultado = {"status": "erro", "texto": "Falha ao preparar a mensagem. Nada foi enviado."}
            resultado["operacao"] = operacao
            resultado["transporte"] = "desktop"
            self.whatsapp_preparacao_pronta.emit(json.dumps(resultado, ensure_ascii=False))

        threading.Thread(target=preparar, daemon=True, name="whatsapp-preparar").start()

    @Slot(int, str)
    def _whatsapp_web_preparado(self, operacao, payload):
        if operacao != self._whatsapp_operacao or self._fechando:
            return
        try:
            resultado = json.loads(payload)
        except (TypeError, ValueError):
            resultado = {"status": "erro", "texto": "Falha ao ler o resultado do WhatsApp Web."}
        resultado["operacao"] = operacao
        resultado["transporte"] = "web"
        self._whatsapp_preparado(json.dumps(resultado, ensure_ascii=False))

    @Slot(int, str)
    def _whatsapp_web_enviado(self, operacao, payload):
        if operacao != self._whatsapp_envio_operacao or self._fechando:
            return
        self._whatsapp_envio_operacao = 0
        self._whatsapp_enviado(payload)

    @Slot(str)
    def _whatsapp_preparado(self, payload):
        try:
            resultado = json.loads(payload)
        except (TypeError, ValueError):
            return
        if resultado.get("operacao") != self._whatsapp_operacao or self._fechando:
            return
        self._whatsapp_preparando = False
        log_module.log(f"[whatsapp] preparação status={str(resultado.get('status') or 'desconhecido')[:40]}")
        if resultado.get("status") == "ambiguo":
            opcoes = [str(o).strip() for o in resultado.get("opcoes", []) if str(o).strip()]
            if len(opcoes) >= 2:
                token = resultado["operacao"]
                self._whatsapp_escolha_pendente = {
                    "token": token,
                    "opcoes": opcoes,
                    "mensagem": resultado.get("mensagem", ""),
                    "expira": time.monotonic() + 120,
                }
                self.mostrar_chat.emit()
                self.chat_voz.emit(json.dumps({
                    "role": "assistant",
                    "texto": resultado.get("texto") or "Qual contato?",
                    "whatsapp_opcoes": opcoes,
                    "whatsapp_token": token,
                    "whatsapp_fotos": resultado.get("fotos") or {},
                }, ensure_ascii=False))
                self.chat_fim.emit()
                self._timer_whatsapp.start(120_000)
                return self._aviso_jorge("Escolha o contato na lista. Ainda não preparei nem enviei a mensagem.")
            return self._aviso_jorge(resultado.get("texto") or "Diga outro detalhe para diferenciar os contatos.")
        if resultado.get("status") != "pronto":
            return self._aviso_jorge(resultado.get("texto") or "Não consegui preparar a mensagem.")
        contato, mensagem = resultado.get("contato", ""), resultado.get("mensagem", "")
        if not contato or not mensagem:
            return self._aviso_jorge("A prévia não ficou completa; nada foi enviado.", tom="alerta")
        self._whatsapp_pendente = {
            "contato": contato, "mensagem": mensagem,
            "transporte": resultado.get("transporte", "desktop"),
            "expira": time.monotonic() + 120,
        }
        self.mostrar_chat.emit()
        self.chat_voz.emit(json.dumps({
            "role": "assistant",
            "texto": "Enviar pelo WhatsApp?",
            "whatsapp_confirma": {"contato": contato, "mensagem": mensagem,
                                  "foto": resultado.get("foto")},
        }, ensure_ascii=False))
        self.chat_fim.emit()
        self._timer_whatsapp.start(120_000)
        self._aviso_jorge(f"Confira o destinatário e a mensagem no chat. Confirmar envia para {contato}.",
                          confirmar=True)

    @Slot()
    def _expirar_whatsapp(self):
        agora = time.monotonic()
        escolha, pendente = self._whatsapp_escolha_pendente, self._whatsapp_pendente
        faltam = [p["expira"] - agora for p in (escolha, pendente) if p and p["expira"] > agora]
        if faltam:      # QTimer grosso pode disparar até ~5% antes do prazo: reagenda o que sobrou
            self._timer_whatsapp.start(int(min(faltam) * 1000) + 50)
        if escolha and agora >= escolha["expira"]:
            self._whatsapp_escolha_pendente = None
            return self._aviso_jorge("A lista de contatos expirou. Nada foi preparado ou enviado.")
        if pendente and agora >= pendente["expira"]:
            self._whatsapp_pendente = None
            self._aviso_jorge("A confirmação expirou. Nada foi enviado; o texto continua como rascunho.")

    @Slot(int, int)
    def selecionar_contato_whatsapp(self, token, indice):
        """Uma opção da lista apenas inicia nova verificação; nunca confirma o envio."""
        pendente = self._whatsapp_escolha_pendente
        if not pendente or token != pendente["token"]:
            return self._aviso_jorge("Essa lista de contatos não está mais ativa.")
        if time.monotonic() >= pendente["expira"]:
            self._whatsapp_escolha_pendente = None
            self._timer_whatsapp.stop()
            return self._aviso_jorge("A lista de contatos expirou. Nada foi preparado ou enviado.")
        if indice < 0 or indice >= len(pendente["opcoes"]):
            return self._aviso_jorge("Essa opção não é válida. Escolha um contato da lista.")
        contato = pendente["opcoes"][indice]
        mensagem = pendente["mensagem"]
        self._whatsapp_escolha_pendente = None
        self._timer_whatsapp.stop()
        self._pedir_whatsapp({"contato": contato, "mensagem": mensagem})

    @Slot(str)
    def _whatsapp_enviado(self, payload):
        try:
            resultado = json.loads(payload)
        except (TypeError, ValueError):
            return
        log_module.log(f"[whatsapp] envio status={str(resultado.get('status') or 'desconhecido')[:40]}")
        texto = resultado.get("texto") or "O WhatsApp não confirmou o envio. Confira a conversa antes de tentar novamente."
        self.chat_voz.emit(json.dumps({"role": "assistant", "texto": texto}, ensure_ascii=False))
        self.chat_fim.emit()
        self._aviso_jorge(texto, tom="calmo" if resultado.get("status") == "enviado" else "alerta")

    def _agir_voz(self, acao, comando):
        cfg = {k: v for k, v in acao.items() if k != "sensivel"}
        if cfg.get("acao") in sistema_mod.ACOES | ACOES_JANELA:
            # comandos instantâneos do PC, mas fora da interface: PowerShell/psutil/Win32 congelavam
            # a ilha por segundos e matavam o canal Qt↔página (a resposta chega pelo _aviso_jorge)
            self._acao_rapida_em_thread(cfg)
            return
        if cfg.get("acao") == "digitar_texto":
            self._digitar_em_thread(cfg, comando)
            return
        if cfg.get("acao") in {"abrir_app", "fechar_app"} and self.app.automacao_apps._item(cfg["app"]) is None:
            # não cadastrado nos Fluxos: procura no PC (Menu Iniciar, atalhos, pastas e arquivos)
            # ou encerra o processo pelo nome. Get-StartApps/os.walk/psutil podem levar segundos e
            # congelar a thread de interface já matou o canal Qt↔página da ilha — vai para uma thread.
            self._pc_acao_em_thread(cfg, comando)
            return
        return self._agir_voz_fluxo(cfg, comando)

    def _acao_rapida_em_thread(self, cfg):
        """Comandos instantâneos (volume, tecla, focar janela...) em worker: a interface não espera."""
        cfg = dict(cfg)

        def trabalhar():
            try:
                texto = self._executar_cfg_plano(cfg)          # auditoria já sai de dentro
            except Exception:
                texto = "Não consegui fazer isso."
            if self._fechando:
                return

            def fim():
                self._ultima_resposta_acao = texto
                self._aviso_jorge(texto)

            self.na_ui.emit(fim)

        threading.Thread(target=trabalhar, daemon=True, name="acao-rapida").start()

    def _executar_cfg_em_thread(self, cfg):
        """Executor do plano/piloto fora da UI: o que não toca Qt roda na thread; o resto volta pra ela."""
        if cfg.get("acao") in ACOES_SEM_QT | sistema_mod.ACOES:
            return self._executar_cfg_plano(cfg)
        return self._na_ui(lambda: self._executar_cfg_plano(cfg))

    def _digitar_em_thread(self, cfg, comando):
        """Digita o texto falado no cursor da janela em foco; roda em thread: a espera do foco dorme."""
        texto = str(cfg.get("texto", ""))[:2000]
        cfg = dict(cfg)

        def trabalhar():
            try:
                from ..sense import tela
                recente = time.monotonic() < getattr(self, "_abriu_app_ate", 0.0)
                if recente:
                    hwnd = tela.janela_nova(getattr(self, "_hwnds_antes_abrir", frozenset()), 8.0,
                                          excluir_pid=os.getpid())
                    if hwnd is None:
                        saiu_de = getattr(self, "_hwnd_antes_abrir", None)
                        if not (saiu_de and tela._esperar_foco_novo(3.0, tela.janela_ativa, saiu_de)):
                            self._pc_acao_pronta.emit(cfg, comando,
                                "O app abriu, mas a janela não veio pra frente; não digitei.")
                            return
                    time.sleep(0.5)                          # o foco demora a assentar na janela nova
                ok = tela.escrever(texto)
                saida = f"Digitei: {texto[:60]}" if ok                     else "O app abriu, mas a janela não veio pra frente; não digitei."
            except Exception:
                saida = "Não consegui digitar."
            if not self._fechando:
                self._pc_acao_pronta.emit(cfg, comando, saida)

        threading.Thread(target=trabalhar, daemon=True, name="digitar").start()

    def _pc_acao_em_thread(self, cfg, comando):
        cfg = dict(cfg)
        if cfg["acao"] == "abrir_app":
            from ..sense import tela as _tela
            self._hwnds_antes_abrir = frozenset(_tela._top_windows())
            self._hwnd_antes_abrir = _tela.janela_ativa()[0]
            self._abriu_app_ate = time.monotonic() + 15.0   # marcado já no despacho: a busca demora

        def trabalhar():
            try:
                if cfg["acao"] == "abrir_app":
                    texto = pc.abrir(cfg["app"]) or ""
                    if not texto or "achei" in texto.lower():
                        self._abriu_app_ate = 0.0           # não abriu: o 'e digita' não espera à toa
                else:
                    texto = self._tarefa_agente({"nome": cfg["app"]})   # encerra pelo nome (protegidos respeitados)
            except Exception:
                texto = ""
            if not self._fechando:
                self._pc_acao_pronta.emit(cfg, comando, texto)

        threading.Thread(target=trabalhar, daemon=True, name="pc-acao").start()

    @Slot(object, str, str)
    def _pc_acao_concluida(self, cfg, comando, texto):
        if not texto:
            # nada encontrado/aberto: o pedido segue o caminho normal (nó do Fluxos ou modelo)
            return self._agir_voz_fluxo(cfg, comando)
        self._ultima_resposta_acao = texto
        self._registrar_auditoria(cfg, texto)
        self._aviso_jorge(texto)

    def _agir_voz_fluxo(self, cfg, comando):
        if self._no_voz_existente(cfg) and self.app.automacao.grafo.get("ativo"):
            # mesma intenção, outra frase: reaproveita o nó que já existe (não cria fluxo novo)
            self.app._executar_acao_automacao(cfg, {})
            self._ultima_resposta_acao = resposta_acao(cfg, False)
            self._registrar_auditoria(cfg, self._ultima_resposta_acao)
            return self._aviso_jorge(self._ultima_resposta_acao)
        criou = self._garantir_no_voz(comando, cfg)
        if self.app.disparar_automacao("comando", comando):
            self._ultima_resposta_acao = resposta_acao(cfg, criou)
            self._registrar_auditoria(cfg, self._ultima_resposta_acao)
            return self._aviso_jorge(self._ultima_resposta_acao)
        self._aviso_jorge("O fluxo de comandos está desligado. Ligue no Fluxos para eu executar.", tom="alerta")

    def _pedir_intencao(self, comando):
        """O modelo local escolhe a ação no catálogo, em segundo plano; a página não espera."""
        self._consultar_modelo(prompt_intencao(comando), self.intencao_pronta, comando)

    def _pedir_plano(self, comando, de_pergunta=False, para_chat=False):
        """Pedido que não é uma ação única: o modelo monta um plano com as ferramentas do agente."""
        liberar_agente()                 # um Esc Esc antigo não pode travar os pedidos seguintes
        self._plano_origem[comando] = {"pergunta": de_pergunta, "chat": para_chat}
        direta = ferramenta_direta(comando)
        if direta:
            return self._plano_recebido(comando, json.dumps({"passos": direta}))
        registro = construir_registro_completo(self, executor=self._executar_cfg_em_thread, niveis=self._niveis_agente())
        self._consultar_modelo(prompt_plano(comando, registro), self.plano_pronto, comando)

    def _consultar_modelo(self, mensagens, sinal, comando):
        from ..mind import glm, nuvem, nvidia
        provedor = "ollama" if self.offline else str(self.app.perms.get("provedor_llm", "glm"))
        if provedor == "glm":
            chave_api = glm.chave(self.app.perms)
            modelo = glm.modelo_texto(self.app.perms)
        elif provedor == "openrouter":
            chave_api = nuvem.chave(self.app.perms)
            modelo = str(self.app.perms.get("openrouter_modelo") or "openrouter/free")
            if chave_api and not nuvem.modelo_gratuito(modelo):
                self.erro.emit("OpenRouter bloqueado: escolha openrouter/free ou um modelo gratuito terminado em :free.")
                return sinal.emit(comando, "")
        elif provedor == "nvidia":
            chave_api = nvidia.chave(self.app.perms)
            modelo = nvidia.modelo(self.app.perms)
        else:
            chave_api = ""
            modelo = escolher_modelo(self._modelos, self._modelo_preferido)
        if provedor in {"glm", "openrouter", "nvidia"} and not chave_api:
            nome = {"glm": "Z.ai", "openrouter": "OpenRouter", "nvidia": "NVIDIA"}[provedor]
            self.erro.emit(f"Chave {nome} ausente; usando Ollama local gratuito.")
            provedor = "ollama"
            modelo = escolher_modelo(self._modelos, self._modelo_preferido)
        if self.offline or not modelo:
            return sinal.emit(comando, "")

        def trabalhar():
            import json as _json
            import urllib.request
            from ..mind.ollama_local import OLLAMA_HOST
            try:
                if chave_api:
                    if provedor == "glm":
                        texto = glm.chat(mensagens, modelo, chave_api)
                    elif provedor == "nvidia":
                        texto = nvidia.chat(mensagens, modelo, chave_api)
                    else:
                        texto = nuvem.chat(mensagens, modelo, chave_api)
                else:
                    corpo = _json.dumps({"model": modelo, "messages": mensagens, "stream": False, "format": "json"}).encode("utf-8")
                    pedido = urllib.request.Request(f"{OLLAMA_HOST}/api/chat", data=corpo, headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(pedido, timeout=60) as resposta:
                        texto = _json.loads(resposta.read().decode("utf-8")).get("message", {}).get("content", "")
            except Exception as erro:
                log_module.log(f"[nucleo] escolha de ação falhou: {type(erro).__name__}")
                texto = ""
                local = escolher_modelo(self._modelos, self._modelo_preferido) if chave_api else ""
                if chave_api and local:
                    try:
                        corpo = _json.dumps({"model": local, "messages": mensagens, "stream": False, "format": "json"}).encode("utf-8")
                        pedido = urllib.request.Request(f"{OLLAMA_HOST}/api/chat", data=corpo, headers={"Content-Type": "application/json"})
                        with urllib.request.urlopen(pedido, timeout=60) as resposta:
                            texto = _json.loads(resposta.read().decode("utf-8")).get("message", {}).get("content", "")
                        self.erro.emit("Provedor remoto indisponível; usei o modelo local gratuito.")
                    except Exception as erro_local:
                        log_module.log(f"[nucleo] fallback local falhou: {type(erro_local).__name__}")
                if not texto:
                    if isinstance(erro, glm.ErroGLM):
                        self.erro.emit(str(erro))
                    elif provedor == "openrouter":
                        self.erro.emit("O OpenRouter gratuito não respondeu. Tente novamente ou escolha Ollama local.")
                    else:
                        self.erro.emit("O provedor de IA não respondeu. Tente novamente.")
            if not self._fechando:
                sinal.emit(comando, texto)

        threading.Thread(target=trabalhar, daemon=True, name="escolha-acao").start()

    def _intencao_recebida(self, comando, texto):
        acao = interpretar_resposta(texto)
        if acao is None:
            return self._pedir_plano(comando)
        if acao.get("sensivel"):
            self._pendente_voz = (acao, comando)
            return self._aviso_jorge(f"Quer que eu fechar {acao['app']}?", confirmar=True)
        self._agir_voz(acao, comando)

    def _plano_recebido(self, comando, texto):
        origem = self._plano_origem.pop(comando, {})
        passos = plano_do_modelo(texto)
        registro = construir_registro_completo(self, executor=self._executar_cfg_em_thread, niveis=self._niveis_agente())
        if not passos:
            if origem.get("pergunta"):
                return self._perguntar_jorge(comando)
            self._pedidos_nao_atendidos.append(comando)
            return self._aviso_jorge("Ainda não sei fazer isso. Anotei o pedido para você decidir criar a ação.")
        para_chat = bool(origem.get("chat"))
        if all((registro.obter(p["ferramenta"]) or {}).get("nivel") == "livre" for p in passos):
            return self._rodar_plano_em_thread(registro, passos, comando, para_chat)
        nomes = [registro.obter(p["ferramenta"])["descricao"].rstrip(".") for p in passos if registro.obter(p["ferramenta"])]
        self._plano_pendente = (registro, passos, comando, True, para_chat)
        return self._aviso_jorge("Vou fazer: " + "; ".join(nomes) + ". Quer que eu faça?", confirmar=True)

    def _continuar_plano(self, sim):
        registro, faltam, pedido, previa, para_chat = self._plano_pendente
        self._plano_pendente = None
        if not sim:
            return self._aviso_jorge("Cancelado.")
        return self._rodar_plano_em_thread(registro, faltam, pedido, para_chat, pausado=not previa)

    def _rodar_plano_em_thread(self, registro, passos, pedido, para_chat, pausado=False):
        """executar_plano na UI congelava a ilha: worker roda e a fala volta pelo na_ui."""
        def trabalhar():
            try:
                if pausado:
                    resultados, faltam = executar_plano_com_pausa(registro, passos, aprovar=True)
                else:
                    resultados, faltam = executar_plano(registro, passos,
                                                      pedir_permissao=lambda n, v: True), []
            except Exception as erro:
                resultados, faltam = [{"ferramenta": "plano", "ok": False, "motivo": str(erro)}], []
            if not self._fechando:
                self.na_ui.emit(lambda: self._dizer_plano(registro, pedido, resultados, faltam, para_chat))

        threading.Thread(target=trabalhar, daemon=True, name="plano").start()

    def _dizer_plano(self, registro, pedido, resultados, faltam, para_chat=False):
        partes = [r["resultado"] if r["ok"] and isinstance(r["resultado"], str)
                  else f"Consultei {r['ferramenta']}." if r["ok"] else f"Não fiz {r['ferramenta']}: {r['motivo']}."
                  for r in resultados]
        texto = " ".join(partes) or "Não executei nada."
        tela_analise = any(r.get("ferramenta") == "tela_ver" and r.get("ok") for r in resultados)
        longo = len(texto) > LIMITE_BALAO
        if para_chat or longo:
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": texto}, ensure_ascii=False))
            self.chat_fim.emit()
        balao = "Respondi no chat." if longo else texto
        if not faltam:
            return self._aviso_jorge(balao, falar=not tela_analise)
        self._plano_pendente = (registro, faltam, pedido, False, para_chat)
        proximo = registro.obter(faltam[0]["ferramenta"])["descricao"]
        return self._aviso_jorge(f"{balao} Quer que eu continue? Próximo passo: {proximo}", confirmar=True)

    def _extras_agente(self, cfg):
        acao = cfg["acao"]
        memoria = Path(self.app.paths.memory)
        if acao in ("prateleira_ler", "prateleira_adicionar"):
            from ..compacta.prateleira import Prateleira
            prateleira = Prateleira(memoria / "prateleira.json")
            if acao == "prateleira_ler":
                nomes = [i["nome"] for i in prateleira.listar()][:12]
                return "Na Prateleira: " + "; ".join(nomes) if nomes else "A Prateleira está vazia."
            caminho = Path(str(cfg.get("caminho", "")).strip('"'))
            if not caminho.exists():
                return "Esse arquivo não existe."
            if prateleira.adicionar([caminho]):
                return f"Guardei {caminho.name} na Prateleira."
            return "Isso já está na Prateleira."
        if acao == "notificacoes_ler":
            from ..sense import notificacoes_windows
            dados = notificacoes_windows.listar()
            itens = dados.get("itens", [])
            if not itens:
                estado = {"sem_permissao": "sem permissão do Windows", "requer_msix": "indisponível sem identidade do app"}.get(dados.get("estado"), "nenhuma")
                return f"Sem notificações ({estado})."
            linhas = [f"{i['app']}: {i['titulo']}" for i in itens[:5]]
            return f"{len(itens)} notificação(ões): " + "; ".join(linhas)[:400]
        caminho = Path(str(cfg.get("caminho", "")).strip('"'))
        if not caminho.exists():
            return "Essa imagem não existe."
        if caminho.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            return "Isso não é uma imagem que eu aceito como papel de parede."
        from ..compacta import wallpapers
        return "Papel de parede trocado." if wallpapers.aplicar_imagem(caminho) else "Não consegui trocar o papel de parede."

    def _clipboard_agente(self):
        try:
            dados = json.loads((Path(self.app.paths.memory) / "clipboard.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            dados = []
        textos = [i["texto"][:120] for i in dados if isinstance(i, dict) and i.get("texto")][:5]
        return "Últimos itens copiados: " + "; ".join(textos) if textos else "A área de transferência está vazia."

    def _tarefa_agente(self, cfg):
        from ..compacta.tarefas import PROTEGIDOS
        nome = str(cfg.get("nome", "")).strip().lower()
        if not nome:
            return "Diga o nome do programa."
        if nome in PROTEGIDOS:
            return f"{nome} é protegido e não posso encerrar."
        import psutil
        terminou = 0
        for proc in psutil.process_iter(["pid", "name"]):
            alvo = str(proc.info["name"] or "").lower()
            # nome exato: "r" ou "note" não podem derrubar tudo que só contém o trecho
            if proc.pid != os.getpid() and alvo in {nome, nome + ".exe"} and alvo not in PROTEGIDOS:
                try:
                    proc.terminate()
                    terminou += 1
                except (psutil.Error, OSError):
                    pass
        return f"Encerrei {terminou} processo(s) de {nome}." if terminou else f"Não encontrei um programa chamado {nome}."

    def _evento_agente(self, cfg):
        item = Lembretes(Path(self.app.paths.memory) / "lembretes.json").adicionar(str(cfg.get("texto", "")))
        if not item:
            return "Não entendi a data e a hora do evento."
        return f"Marquei: {item['texto']} para {item['quando'].replace('T', ' ')}."

    def _notas_agente(self, cfg):
        arquivo = Path(self.app.paths.memory) / "notas.md"
        if cfg["acao"] == "notas_ler":
            atual = notas_arquivo.ler(arquivo).strip()
            return f"Suas notas: {atual[:400]}" if atual else "Suas notas estão vazias."
        anotacao = " ".join(str(cfg.get("texto", "")).split())[:300]
        if not anotacao:
            return "Diga o que devo anotar."
        atual = notas_arquivo.ler(arquivo).rstrip()
        notas_arquivo.gravar(arquivo, (atual + chr(10) if atual else "") + f"- {anotacao}" + chr(10))
        return f"Anotei: {anotacao}."

    def _ver_tela(self):
        """Tira o print e pede a um modelo com visão; a descrição chega depois no chat.

        Usa primeiro o provedor selecionado (GLM ou OpenRouter gratuito); se falhar, tenta visão local do Ollama.
        Não usa um modelo pago como alternativa silenciosa.
        """
        from ..mind import glm, nuvem
        from ..sense import tela
        provedor = "ollama" if self.offline else str(self.app.perms.get("provedor_llm", "glm"))
        visao = [m for m in self._modelos if any(k in m.lower() for k in ("-vl", ":vl", "llava", "vision", "gemma3"))]
        tentativas = []
        chave_api = ""
        modelo_nuvem = ""
        if provedor == "glm":
            chave_api = glm.chave(self.app.perms)
            modelo_nuvem = glm.modelo_visao(self.app.perms)
            if chave_api:
                tentativas.append(("glm", modelo_nuvem))
        elif provedor == "openrouter":
            chave_api = nuvem.chave(self.app.perms)
            modelo_nuvem = str(self.app.perms.get("openrouter_visao") or "")
            if chave_api and modelo_nuvem and nuvem.modelo_gratuito(modelo_nuvem):
                tentativas.append(("openrouter", modelo_nuvem))
        if visao and not self.offline:
            tentativas.append(("local", sorted(visao, key=lambda m: 0 if "qwen3-vl" in m else 1)[0]))
        if not tentativas:
            # Sem modelo de visão: leio a estrutura da janela e peço ao modelo de
            # conversa que resuma em prosa — a lista crua de elementos é difícil de ler.
            hwnd, titulo, processo = tela.janela_ativa()
            estrutura = tela.resumir(tela.ler_janela(hwnd), titulo, processo)
            self._perguntar_jorge("Resuma em duas frases o que está nesta janela: " + estrutura)
            return "Descrevi no chat."
        png = tela.capturar_png()
        if not png:
            return "Não consegui capturar a tela."
        png = tela.reduzir_imagem(png)
        frase_espera = self._agendar_audio_espera_imagem()

        def trabalhar():
            texto = ""
            for origem, modelo in tentativas:
                try:
                    if origem == "local":
                        texto = tela.descrever_com_visao(modelo, PERGUNTA_TELA, png)
                    elif origem == "glm":
                        texto = glm.visao(PERGUNTA_TELA, png, chave_api)
                    else:
                        texto = nuvem.visao(PERGUNTA_TELA, png, modelo, chave_api)
                except Exception as erro:
                    log_module.log(f"[nucleo] visão {origem} ({modelo}) falhou: {type(erro).__name__}")
                    if origem in {"glm", "openrouter"}:
                        detalhe = str(erro) if isinstance(erro, glm.ErroGLM) else "O provedor de visão falhou."
                        if any(origem_tentativa == "local" for origem_tentativa, _ in tentativas):
                            detalhe += " Vou tentar o modelo local gratuito."
                        self.erro.emit(detalhe)
                    texto = ""
                if texto:
                    break
            if not self._fechando:
                self.visao_pronta.emit(texto or "Não consegui olhar a tela agora. Tente de novo em instantes.")

        threading.Thread(target=trabalhar, daemon=True, name="visao-tela").start()
        return frase_espera

    def _visao_recebida(self, texto):
        self._finalizar_audio_espera_imagem()
        self.chat_voz.emit(json.dumps({"role": "assistant", "texto": texto}, ensure_ascii=False))
        self.chat_fim.emit()
        self._aviso_jorge("Respondi no chat." if len(texto) > LIMITE_BALAO else texto)

    def _niveis_agente(self):
        try:
            dados = json.loads(str(self.app.perms.get("agente_niveis", "") or "{}"))
        except ValueError:
            return {}
        return dados if isinstance(dados, dict) else {}

    def _apis_agente(self, cfg):
        """Ferramentas de dados externos; a falha de rede vira resposta amigável."""
        from ..automacao import apis_externas
        acao = cfg["acao"]
        try:
            if acao == "clima":
                cidade = cfg.get("cidade") or self.app.perms.get("clima_cidade")
                return apis_externas.clima(cidade)
            if acao == "cotacao":
                return apis_externas.cotacao(cfg.get("moeda", "USD"))
            if acao == "noticias":
                return apis_externas.noticias()
            if acao == "traduzir":
                return apis_externas.traduzir(cfg.get("texto"), cfg.get("para", "en"))
            if acao == "web_pesquisar":
                resposta = apis_externas.pesquisar(cfg.get("termo"))
                if "não achou" in resposta.lower():
                    # A resposta instantânea cobre pouco: o modelo responde pelo que sabe.
                    self._perguntar_jorge(str(cfg.get("termo") or ""))
                    return "Não achei resposta instantânea — perguntei ao modelo; a resposta chega no chat."
                return resposta
            return apis_externas.http_pedir(cfg.get("url"), cfg.get("metodo", "GET"))
        except Exception as erro:
            log_module.log(f"[nucleo] api externa {acao} falhou: {type(erro).__name__}")
            return "Sem internet ou o serviço não respondeu agora."

    def _janela_agente(self, cfg):
        """Atalhos e janelas: aperta ctrl+z, foca o Chrome, janela pro outro monitor, fecha a atual."""
        from ..sense import tela
        acao = cfg.get("acao")
        if acao == "tecla":
            seq = str(cfg.get("sequencia", ""))
            for parte in seq.split(","):
                if not tela.teclas(parte):
                    return f"Tecla não permitida ou desconhecida: {parte}."
            return f"Apertei {seq}."
        if acao == "clique":
            return "Cliquei." if tela.clicar_aqui() else "Não consegui clicar."
        if acao == "janela_monitor":
            lado = "esquerda" if cfg.get("lado") == "esquerda" else "direita"
            return "Joguei pro outro monitor." if tela.teclas(f"win+shift+{lado}")                 else "Não consegui mover a janela."
        if acao == "janela_fechar":
            hwnd, titulo, _proc = tela.janela_ativa()
            if not hwnd:
                return "Não achei a janela em foco."
            if tela._nosso_pid(hwnd, os.getpid()):
                return "Essa janela é minha — não vou me fechar."
            import win32gui
            win32gui.PostMessage(hwnd, 0x0010, 0, 0)   # WM_CLOSE: o app decide, pede pra salvar se preciso
            return f"Fechei {titulo or 'a janela'}."
        if acao == "focar_janela":
            return self._focar_janela(str(cfg.get("app", "")))
        return "Não sei fazer isso ainda."

    def _focar_janela(self, nome):
        """Traz pra frente a janela cujo título ou processo bate com o nome falado."""
        import psutil
        import win32gui
        import win32process
        from ..automacao import pc as _pc
        from ..sense import tela
        pedido = _pc._chave(nome)
        if not pedido:
            return "Focar em qual janela?"
        melhor, nota_melhor, titulo_melhor = None, 0, ""
        for hwnd in tela._top_windows():
            if tela._nosso_pid(hwnd, os.getpid()):
                continue
            titulo = _pc._chave(win32gui.GetWindowText(hwnd))
            nota = 0
            if pedido in titulo:
                nota = 100 - len(titulo) // 20          # título mais direto ganha
            elif all(p in titulo.split() for p in pedido.split()):
                nota = 60
            else:
                try:
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    if pedido in _pc._chave(psutil.Process(pid).name()):
                        nota = 40
                except Exception:
                    pass
            if nota > nota_melhor:
                melhor, nota_melhor, titulo_melhor = hwnd, nota, win32gui.GetWindowText(hwnd)
        if melhor is None:
            return f"Não achei nenhuma janela de {nome}."
        tela.trazer_para_frente(melhor)
        return f"Foquei {titulo_melhor or nome}."

    def _sistema_agente(self, cfg):
        """Ações do PC (hora, volume, brilho, bloqueio, energia, status, resumo do dia): resposta direta."""
        acao = cfg.get("acao")
        if acao == "hora":
            return sistema_mod.hora_agora()
        if acao == "resumo_dia":
            cidade = str(cfg.get("cidade") or self.app.perms.get("clima_cidade") or "")
            return sistema_mod.resumo_dia(Path(self.app.paths.memory), cidade)
        if acao == "status_pc":
            return sistema_mod.status_pc()
        if acao in {"volume", "brilho"}:
            nivel = cfg.get("nivel")
            try:
                nivel = int(nivel) if str(nivel or "").strip() != "" else None
            except (TypeError, ValueError):
                nivel = None
            func = sistema_mod.volume if acao == "volume" else sistema_mod.brilho
            return func(cfg.get("comando", "ver"), nivel)
        if acao == "bloquear":
            return sistema_mod.bloquear()
        if acao == "energia":
            return sistema_mod.energia(cfg.get("comando", "desligar"))
        return "Não sei fazer isso ainda."

    def _executar_cfg_plano(self, cfg):
        if cfg.get("acao") in ACOES_JANELA:
            texto = self._janela_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") in sistema_mod.ACOES:
            texto = self._sistema_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") in ("clima", "cotacao", "noticias", "web_pesquisar", "http_pedir", "traduzir"):
            texto = self._apis_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") in ("tela_clicar", "tela_digitar", "tela_teclas", "tela_rolar", "tela_apontar"):
            from ..sense import tela
            hwnd, _titulo, _processo = tela.janela_ativa()
            if cfg["acao"] == "tela_clicar":
                texto = (f"Cliquei em {cfg['nome']}." if tela.clicar(hwnd, cfg.get("nome"))
                         else f"Não achei {cfg.get('nome')} na janela ativa.")
            elif cfg["acao"] == "tela_digitar":
                if not str(cfg.get("texto", "")).strip():
                    texto = "Digitar o quê?"
                else:
                    texto = (f"Digitei em {cfg['campo']}." if tela.digitar(hwnd, cfg.get("campo"), cfg["texto"])
                             else f"Não achei o campo {cfg.get('campo')}, ou ele é protegido.")
            elif cfg["acao"] == "tela_teclas":
                seq = cfg.get("sequencia")
                texto = (f"Apertei {seq}." if tela.teclas(seq)
                         else f"Tecla não permitida ou desconhecida: {seq}.")
            elif cfg["acao"] == "tela_rolar":
                texto = ("Rolei a janela." if tela.rolar(hwnd, cfg.get("direcao"))
                         else "Não consegui rolar essa janela.")
            else:
                texto = (f"Cliquei em {cfg['nome']} com o mouse." if tela.apontar(hwnd, cfg.get("nome"))
                         else f"Não achei {cfg.get('nome')} para apontar.")
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") in ("prateleira_ler", "prateleira_adicionar", "notificacoes_ler", "wallpaper_definir"):
            texto = self._extras_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "tela_ler":
            from ..sense import tela
            hwnd, titulo, processo = tela.janela_ativa()
            texto = tela.resumir(tela.ler_janela(hwnd), titulo, processo)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "clipboard_ler":
            texto = self._clipboard_agente()
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "telegram_enviar":
            texto = self._telegram_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "piloto":
            texto = self._iniciar_piloto(cfg.get("objetivo"))
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "tarefa_encerrar":
            texto = self._tarefa_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "evento_criar":
            texto = self._evento_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") in ("notas_ler", "notas_anotar"):
            texto = self._notas_agente(cfg)
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "tela_ver":
            texto = self._ver_tela()
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "abrir_aba":
            aba = cfg.get("aba")
            if aba not in ABAS_COMPACTA:
                return "Não tenho uma aba com esse nome."
            self.abrir_aba.emit(aba)
            texto = f"Abri a aba {aba}."
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "fechar_app" and self.app.automacao_apps._item(cfg.get("app")) is None:
            texto = self._tarefa_agente({"nome": cfg.get("app")})
            self._registrar_auditoria(cfg, texto)
            return texto
        if cfg.get("acao") == "abrir_app" and cfg.get("app") and self.app.automacao_apps._item(cfg["app"]) is None:
            # não cadastrado no Hub: procura no PC, como o "abre ..." por voz
            texto = pc.abrir(cfg["app"]) or f"Não achei nada chamado {cfg['app']} no seu PC."
            self._registrar_auditoria(cfg, texto)
            return texto
        erro = validar_cfg(cfg)
        if erro:
            return erro
        self.app._executar_acao_automacao(cfg, {})
        texto = resposta_acao(cfg, False)
        self._registrar_auditoria(cfg, texto)
        return texto

    def _registrar_auditoria(self, cfg, resultado):
        self._auditoria = (self._auditoria + [{"acao": cfg.get("acao"), "detalhe": {k: v for k, v in cfg.items() if k != "acao"},
                                              "resultado": resultado, "quando": time.strftime("%H:%M:%S")}])[-100:]
        log_module.log(f"[nucleo] {cfg.get('acao')}: {resultado}")

    def _no_voz_existente(self, cfg):
        return any(n["tipo"] == "acao" and n["config"] == cfg for n in self.app.automacao.grafo["nos"])

    def _garantir_no_voz(self, comando, cfg):
        """Cria, se faltar, o gatilho "comando" com esse texto e a ação; devolve se criou."""
        motor = self.app.automacao
        filtro = comando.strip()
        grafo = motor.grafo
        if any(n["tipo"] == "gatilho" and n["config"]["evento"] == "comando"
               and n["config"]["filtro"].casefold() == filtro.casefold() for n in grafo["nos"]):
            return False
        base = int(time.time() * 1000)
        ids = {"g": f"voz-g{base}", "a": f"voz-a{base}", "f": f"voz-f{base}"}
        y = max((n["y"] for n in grafo["nos"]), default=0) + 120
        novos = [
            {"id": ids["g"], "tipo": "gatilho", "nome": "", "x": 60, "y": y, "config": {"evento": "comando", "filtro": filtro}},
            {"id": ids["a"], "tipo": "acao", "nome": "", "x": 330, "y": y, "config": cfg},
            {"id": ids["f"], "tipo": "fim", "nome": "", "x": 600, "y": y, "config": {}},
        ]
        arestas = [
            {"id": f"voz-e1{base}", "origem": ids["g"], "porta": "saida", "destino": ids["a"]},
            {"id": f"voz-e2{base}", "origem": ids["a"], "porta": "saida", "destino": ids["f"]},
        ]
        motor.definir({"versao": grafo.get("versao", 2), "ativo": True,
                       "nos": grafo["nos"] + novos, "arestas": grafo["arestas"] + arestas}, salvar=True)
        return True

    def _frase_espera_imagem(self):
        """Frases curtas fixas, faladas localmente sem consultar outra LLM."""
        frases = (
            "Vou analisar a imagem agora e já te conto o que encontrar.",
            "Estou conferindo os detalhes da captura; já te respondo.",
        )
        frase = frases[self._indice_fala_analise % len(frases)]
        self._indice_fala_analise += 1
        return frase

    def _agendar_audio_espera_imagem(self):
        """Só fala o aviso local se a análise ainda estiver em andamento após 450 ms."""
        self._timer_audio_imagem.stop()
        self._audio_imagem_texto = self._frase_espera_imagem()
        self._audio_imagem_ativa = True
        self._audio_imagem_tocou = False
        self._timer_audio_imagem.start(450)
        return self._audio_imagem_texto

    @Slot()
    def _tocar_audio_espera_imagem(self):
        if self._audio_imagem_ativa and self._audio_imagem_texto and not self._fechando:
            self._audio_imagem_tocou = bool(self._voz.speak(self._audio_imagem_texto))

    def _finalizar_audio_espera_imagem(self):
        if not self._audio_imagem_ativa and not self._audio_imagem_texto:
            return
        self._timer_audio_imagem.stop()
        if self._audio_imagem_tocou:
            self._voz.cancel()
        self._audio_imagem_ativa = False
        self._audio_imagem_texto = ""
        self._audio_imagem_tocou = False

    def _aviso_jorge(self, texto, tom="calmo", confirmar=False, *, voz_local=False, falar=True):
        remoto = self._remoto
        if remoto is not None and time.monotonic() < remoto["ate"]:
            if not remoto["entregue"]:
                remoto["aviso"] = texto              # resposta do turno remoto em andamento
            else:
                self._canal_enviar(remoto, texto)    # aviso tardio (ex.: "Mensagem enviada" do WhatsApp)
        self._falando_ate = time.monotonic() + min(20.0, 1.5 + len(texto) * 0.08)
        if falar:
            self._ultimo_aviso_txt = texto
        self.aviso.emit(json.dumps({"texto": texto, "tom": tom, "origem": "jorge", "confirmar": confirmar},
                                   ensure_ascii=False))
        if falar:
            if voz_local:
                self._voz.speak(texto)
            else:
                self.falar_resposta(self._modelo_voz, texto)

    def _perguntar_jorge(self, pergunta, exibido=None):
        from ..mind import glm, nuvem, nvidia
        self._dormindo = False
        provedor = "ollama" if self.offline else str(self.app.perms.get("provedor_llm", "glm"))
        if provedor == "glm":
            chave_api = glm.chave(self.app.perms)
            modelo = glm.modelo_texto(self.app.perms)
        elif provedor == "openrouter":
            chave_api = nuvem.chave(self.app.perms)
            modelo = str(self.app.perms.get("openrouter_modelo") or "openrouter/free")
            if chave_api and not nuvem.modelo_gratuito(modelo):
                return self._aviso_jorge(
                    "OpenRouter bloqueado: escolha openrouter/free ou um modelo gratuito terminado em :free.",
                    tom="alerta")
        elif provedor == "nvidia":
            chave_api = nvidia.chave(self.app.perms)
            modelo = nvidia.modelo(self.app.perms)
        else:
            chave_api = ""
            modelo = escolher_modelo(self._modelos, self._modelo_preferido)
        if provedor in {"glm", "openrouter", "nvidia"} and not chave_api:
            nome = {"glm": "Z.ai", "openrouter": "OpenRouter", "nvidia": "NVIDIA"}[provedor]
            self.erro.emit(f"Chave {nome} ausente; usando Ollama local gratuito.")
            provedor = "ollama"
            modelo = escolher_modelo(self._modelos, self._modelo_preferido)
        if self.offline or not modelo:
            return self._aviso_jorge("Não tenho um modelo pronto para responder agora.", tom="alerta")
        self._voz_resposta = ""
        self._modelo_voz = modelo
        self._turno_voz = exibido or pergunta
        self._turno_voz_desde = time.monotonic()
        self.chat_voz.emit(json.dumps({"role": "user", "texto": exibido or pergunta}, ensure_ascii=False))
        curta = {"role": "system", "content": "Responda em no máximo duas frases curtas, em português do Brasil, "
                                              "sem markdown, como se estivesse falando em voz alta."}
        sistema = self._sistema_mente() or {"role": "system", "content": "Você é o Núcleo, assistente do Pestinha."}
        mensagens = [sistema, curta, *self._historico_voz, {"role": "user", "content": pergunta}]
        if chave_api:
            self._fallback_voz = mensagens
            def trabalhar():
                try:
                    if provedor == "glm":
                        texto = glm.chat(mensagens, modelo, chave_api, timeout=90)
                    elif provedor == "nvidia":
                        texto = nvidia.chat(mensagens, modelo, chave_api, timeout=90)
                    else:
                        texto = nuvem.chat(mensagens, modelo, chave_api, timeout=90)
                except Exception as erro:
                    log_module.log(f"[jorge-voz] provedor remoto falhou: {type(erro).__name__}")
                    self.voz_nuvem_erro.emit(
                        str(erro) if type(erro).__name__ == "ErroGLM"
                        else "O provedor remoto não respondeu. Tente novamente.")
                    return
                if not self._fechando:
                    self.nuvem_voz_pronta.emit(texto)
            threading.Thread(target=trabalhar, daemon=True, name="jorge-nuvem").start()
            return
        self._ollama_voz.chat_stream_async(modelo, mensagens)

    def _voz_nuvem_recebida(self, texto):
        """Resposta inteira da nuvem (sem stream): segue o mesmo fim de turno da voz local."""
        self._voz_resposta = str(texto or "")
        if not self._voz_resposta.strip():
            return self._voz_erro("a nuvem não respondeu")
        self._voz_fim()
        self.chat_fim.emit()

    @Slot(str)
    def _voz_provedor_erro(self, mensagem):
        local = escolher_modelo(self._modelos, self._modelo_preferido)
        mensagens, self._fallback_voz = getattr(self, "_fallback_voz", None), None
        if local and mensagens and not self.offline:
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": f"{str(mensagem)[:180]} Respondendo com o modelo local gratuito."},
                                          ensure_ascii=False))
            self._modelo_voz = local
            return self._ollama_voz.chat_stream_async(local, mensagens)
        self._voz_resposta = ""
        self._turno_voz = None
        self._aviso_jorge(str(mensagem)[:220], tom="alerta")

    @Slot(str, str)
    def extrair_documento(self, nome, dados_b64):
        """PDF ou Word do chat: o texto volta para a página (nada é gravado em disco)."""
        try:
            dados = base64.b64decode(dados_b64, validate=True)
        except (ValueError, TypeError):
            dados = b""
        texto = extrair_texto(nome, dados) if 0 < len(dados) <= LIMITE_DOCUMENTO else None
        self.documento_extraido.emit(json.dumps({"nome": str(nome)[:200], "texto": texto}, ensure_ascii=False))

    def _sistema_mente(self, arquivos=False):
        """Personalidade da mente (pets/<pet>/persona_mente.txt) para o chat e para a voz: a mesma pessoa."""
        mente = getattr(self.app, "mente", None) or {}
        if not (self.app.perms.get("mente_llm", True) and mente):
            return None
        nome = str(mente.get("nome") or "Núcleo")[:40]
        persona = str(mente.get("persona") or "")[:800]
        texto = (f"Você é {nome}, a mente do Pestinha — o lado que pensa e explica. "
                 f"{persona} Responda em português do Brasil.")
        if arquivos and self.app.perms.get("ia_arquivos", True):
            texto += (" Só quando o usuário pedir um arquivo ou quando a resposta for um documento/código para "
                      "salvar, entregue-o num bloco ```arquivo:nome.ext``` com o conteúdo completo — o chat o "
                      "oferece para download. NUNCA envolva a resposta da conversa nesse bloco.")
        return {"role": "system", "content": texto}

    def _voz_token(self, pedaco):
        self._voz_resposta = (self._voz_resposta + pedaco)[-2_000:]

    def _voz_fim(self):
        texto, self._voz_resposta = limpar_frase(self._voz_resposta), ""
        if texto:
            if self._turno_voz:
                self._historico_voz = (self._historico_voz + [
                    {"role": "user", "content": self._turno_voz}, {"role": "assistant", "content": texto}])[-HISTORICO_VOZ:]
            if self.app.perms.get("voz_conversa_continua"):
                self._conversa_ate = time.monotonic() + CONVERSA_S
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": texto}, ensure_ascii=False))
            self._aviso_jorge(texto)
            if texto.rstrip().endswith("?"):        # ele perguntou: uma resposta sua vale sem "Ok Núcleo"
                self._armado_ate = self._falando_ate + ARMADO_S
        self._turno_voz = None

    def _voz_erro(self, mensagem):
        self._erro_ate = time.monotonic() + 2.5
        self._voz_resposta = ""
        self._turno_voz = None
        self._aviso_jorge("Não consegui responder agora.", tom="alerta")
        log_module.log(f"[jorge-voz] {mensagem}")

    # ----- chat local (Ollama) -----
    @Slot()
    def listar_modelos(self):
        self._ollama.list_models_async()

    @Slot(str, str)
    def enviar_chat(self, modelo, mensagens):
        if not self._turno_do_canal:
            self._remoto = None          # conversa digitada no PC não vai para o canal remoto
        if self.offline:
            self.erro.emit("Modo avião ativo: o chat local está desligado.")
            self.chat_fim.emit()
            return
        try:
            lista = json.loads(mensagens)
        except ValueError:
            self.erro.emit("Mensagem inválida.")
            self.chat_fim.emit()
            return
        if not isinstance(lista, list):
            lista = []
        ultima = next((m for m in reversed(lista) if isinstance(m, dict) and m.get("role") == "user"), None)
        if ultima and len(str(ultima.get("content", ""))) <= 80 and eh_descanso(str(ultima.get("content", ""))):
            # pedido de silêncio digitado no chat: o Jorge para de conversar sem chamar o modelo
            self._dormir_jorge()
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": "Tá bom, fico quieto."}, ensure_ascii=False))
            self.chat_fim.emit()
            return
        texto_chat = tirar_endereco(str(ultima.get("content", ""))) if ultima else ""
        modo = pedido_modo_piloto(texto_chat) if texto_chat and not eh_pergunta(texto_chat) else None
        objetivo = objetivo_piloto(texto_chat) if texto_chat and not eh_pergunta(texto_chat) else None
        pedido_voz = pedido_vozid(texto_chat) if texto_chat else None
        if modo is not None:
            self._entrar_modo_piloto(modo, no_chat=True)
            self.chat_fim.emit()
            return
        if texto_chat and (objetivo is not None or pedido_voz or eh_piloto_parar(texto_chat)):
            if objetivo is not None:
                resposta = self._iniciar_piloto(objetivo)
            elif pedido_voz:
                self._vozid_comecar() if pedido_voz == "aprender" else self._vozid_esquecer()
                resposta = "Certo."
            else:
                resposta = self._piloto_parar()
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": resposta}, ensure_ascii=False))
            self.chat_fim.emit()
            return
        if str(self.app.perms.get("provedor_llm")) == "devin":
            # agente escolhido: o que se digita é para ele; os atalhos do PC ficam com a voz
            self._enviar_chat_devin(str(ultima.get("content", "")) if ultima else "",
                                    (ultima or {}).get("images") or [])
            return
        if ultima and 0 < len(texto_chat) <= 200 and (eh_consulta_ferramenta(texto_chat) or ferramenta_direta(texto_chat)) \
                and acao_para(texto_chat) is None:
            # pergunta sobre tela, notas, notificações etc.: consulta a ferramenta, não o modelo
            self._pedir_plano(texto_chat, de_pergunta=True, para_chat=True)
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": "Consultando…"}, ensure_ascii=False))
            self.chat_fim.emit()
            return
        if ultima and 0 < len(texto_chat) <= 200 and not eh_pergunta(texto_chat) and (
                acao_para(texto_chat) is not None or len(passos_voz(texto_chat)) > 1
                or pc.pedido_whatsapp(texto_chat) is not None):
            # pedido de ação digitado (toca música, abre o calendário): executa, em vez de conversar
            pedido_whatsapp = pc.pedido_whatsapp(texto_chat) is not None
            self._ultima_resposta_acao = ""
            self._executar_comando_voz(texto_chat)
            resposta = ("Preparando mensagem para WhatsApp…" if pedido_whatsapp else
                        "Preciso da sua confirmação no balão." if self._pendente_voz else
                        (self._ultima_resposta_acao or "Feito."))
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": resposta}, ensure_ascii=False))
            self.chat_fim.emit()
            return
        if not self.app.perms.get("jorge_visao", True):
            lista = [{k: v for k, v in m.items() if k != "images"} if isinstance(m, dict) else m for m in lista]
        # a mente responde: system com a persona dela entra aqui, no servidor —
        # o JS não precisa saber da persona e nunca a duplica
        sistema = self._sistema_mente(arquivos=True)
        if sistema:
            lista = [sistema] + [m for m in lista
                                 if not (isinstance(m, dict) and m.get("role") == "system")]
        # respostas antigas embrulhadas em ```arquivo:``` voltam como texto puro —
        # senão o modelo copia o próprio erro e embrulha tudo de novo
        for m in lista:
            if isinstance(m, dict) and m.get("role") == "assistant" and "arquivo:" in str(m.get("content", "")):
                m["content"] = re.sub(r"```arquivo:\S*\s*(.*?)```", r"\1", str(m["content"]), flags=re.S)[:4_000]
        imagens = any(isinstance(m, dict) and m.get("role") == "user"
                      and isinstance(m.get("images"), list) and m["images"] for m in lista)
        provedor = "ollama" if self.offline else str(self.app.perms.get("provedor_llm", "glm"))
        if provedor == "glm":
            from ..mind import glm
            chave_api = glm.chave(self.app.perms)
            if not chave_api:
                self.erro.emit("Chave Z.ai ausente; usando Ollama local gratuito.")
                modelo_local = modelo or escolher_modelo(self._modelos, self._modelo_preferido)
                if not modelo_local:
                    self.erro.emit("Nenhuma chave GLM ou modelo Ollama local está disponível.")
                    self.chat_fim.emit()
                    return
                if imagens:
                    self._aviso_jorge(self._agendar_audio_espera_imagem(), falar=False)
                self._ollama.chat_stream_async(modelo_local, lista)
                return
            modelo = glm.modelo_visao(self.app.perms) if imagens else glm.modelo_texto(self.app.perms)
            try:
                mensagens_remotas = glm.converter_imagens(lista)
            except ValueError as erro:
                self.erro.emit(str(erro))
                self.chat_fim.emit()
                return
        elif provedor == "openrouter":
            from ..mind import glm, nuvem
            chave_api = nuvem.chave(self.app.perms)
            if not chave_api:
                self.erro.emit("Chave OpenRouter ausente; usando Ollama local gratuito.")
                modelo_local = modelo or escolher_modelo(self._modelos, self._modelo_preferido)
                if not modelo_local:
                    self.erro.emit("Nenhuma chave OpenRouter ou modelo Ollama local está disponível.")
                    self.chat_fim.emit()
                    return
                if imagens:
                    self._aviso_jorge(self._agendar_audio_espera_imagem(), falar=False)
                self._ollama.chat_stream_async(modelo_local, lista)
                return
            modelo = str(self.app.perms.get("openrouter_visao") or "") if imagens else str(
                self.app.perms.get("openrouter_modelo") or "openrouter/free")
            if imagens and not modelo:
                self.erro.emit("Configure no Hub um modelo de visão OpenRouter terminado em :free, ou escolha GLM Free.")
                self.chat_fim.emit()
                return
            if not nuvem.modelo_gratuito(modelo):
                self.erro.emit("OpenRouter bloqueado: escolha openrouter/free ou um modelo terminado em :free.")
                self.chat_fim.emit()
                return
            try:
                mensagens_remotas = glm.converter_imagens(lista)
            except ValueError as erro:
                self.erro.emit(str(erro))
                self.chat_fim.emit()
                return
        elif provedor == "nvidia":
            from ..mind import nvidia
            chave_api = nvidia.chave(self.app.perms)
            if not chave_api:
                self.erro.emit("Chave NVIDIA ausente; usando Ollama local gratuito.")
                modelo_local = modelo or escolher_modelo(self._modelos, self._modelo_preferido)
                if not modelo_local:
                    self.erro.emit("Nenhuma chave NVIDIA ou modelo Ollama local está disponível.")
                    self.chat_fim.emit()
                    return
                self._ollama.chat_stream_async(modelo_local, lista)
                return
            if imagens:
                self.erro.emit("NVIDIA ainda não tem visão configurada — anexe imagens com GLM Free ou Ollama.")
                self.chat_fim.emit()
                return
            modelo = nvidia.modelo(self.app.perms)
            mensagens_remotas = lista
        else:
            self._ollama.chat_stream_async(
                modelo or escolher_modelo(self._modelos, self._modelo_preferido), lista)
            return
        if imagens:
            self._aviso_jorge(self._agendar_audio_espera_imagem(), falar=False)
        self._fallback_chat = None if imagens else (escolher_modelo(self._modelos, self._modelo_preferido), lista)
        self._enviar_chat_remoto(provedor, modelo, chave_api, mensagens_remotas)

    def _enviar_chat_remoto(self, provedor, modelo, chave_api, mensagens):
        from ..mind import glm, nuvem, nvidia
        self._chat_nuvem_id += 1
        operacao = self._chat_nuvem_id

        def trabalhar():
            try:
                if provedor == "glm":
                    texto = glm.chat(mensagens, modelo, chave_api)
                elif provedor == "nvidia":
                    texto = nvidia.chat(mensagens, modelo, chave_api)
                else:
                    texto = nuvem.chat(mensagens, modelo, chave_api)
                erro = ""
            except Exception as exc:
                log_module.log(f"[chat] provedor {provedor} falhou: {type(exc).__name__}")
                erro = str(exc) if type(exc).__name__ == "ErroGLM" else "O provedor remoto não respondeu. Tente novamente."
                texto = ""
            if not self._fechando:
                self.chat_nuvem_pronto.emit(operacao, texto, erro)

        threading.Thread(target=trabalhar, daemon=True, name="chat-provedor-remoto").start()

    # ----- Devin CLI (provedor "devin"): agente local via `devin acp` -----

    def _devin_cliente(self):
        if self._devin is None:
            from ..mind import devin as devin_cli
            pasta = str(self.app.perms.get("devin_cwd") or "").strip()
            if not os.path.isdir(pasta):
                pasta = next(iter(devin_cli.pastas_recentes(1)), os.getcwd())
            self._devin = devin_cli.DevinACP(
                self.app.perms, cwd=pasta,
                ao_token=lambda t: self.token.emit(t),
                ao_fim=lambda stop: self.chat_fim.emit(),
                ao_erro=lambda m: self.erro.emit(m),
                ao_permissao=self._devin_permissao,
                ao_config=self._devin_emitir_config,
                ao_ferramenta=lambda u: self.devin_ferramenta.emit(json.dumps(u, ensure_ascii=False)),
                log=lambda m: log_module.log(m))
        return self._devin

    def _enviar_chat_devin(self, conteudo, imagens=()):
        from ..mind import devin as devin_cli
        if not devin_cli.disponivel(self.app.perms):
            self.erro.emit("Devin CLI não encontrado neste PC (devin.exe dentro do Devin Desktop).")
            self.chat_fim.emit()
            return
        fotos = [i for i in imagens if isinstance(i, str)][:4]
        self._devin_cliente().perguntar(str(conteudo)[:8000], **({"imagens": fotos} if fotos else {}))

    def _devin_permissao(self, desc, opcoes, responder):
        """Agente quer permissão para uma ação: mostra botões no chat (mesmo padrão do WhatsApp)."""
        self._devin_perm_seq += 1
        tok = self._devin_perm_seq
        self._devin_perms[tok] = (responder, [o.get("optionId", "") for o in opcoes])
        nomes = [str(o.get("name") or o.get("optionId") or "?") for o in opcoes]
        self.chat_voz.emit(json.dumps({"role": "assistant",
            "texto": f"O Devin pede permissão: {desc}",
            "devin_opcoes": nomes, "devin_token": tok}, ensure_ascii=False))
        self.mostrar_chat.emit()

    @Slot(int, int)
    def devin_permitir(self, tok, indice):
        pend = self._devin_perms.pop(tok, None)
        if pend is None:
            return
        responder, ids = pend
        responder(ids[indice] if 0 <= indice < len(ids) else None)

    @Slot(str, str)
    def devin_config(self, chave, valor):
        """Troca modo (Code/Plan/Ask/...) ou modelo da sessão Devin ao vivo."""
        if self._devin is not None:
            self._devin.definir_opcao(str(chave)[:30], str(valor)[:100])

    @Slot()
    def devin_estado(self):
        """A página pede modo, modelo e pastas; a sessão abre em segundo plano para já listar as opções."""
        from ..mind import devin as devin_cli
        if not devin_cli.disponivel(self.app.perms):
            self.devin_cfg.emit(json.dumps({"sessionId": None, "cwd": "", "opcoes": {}, "pastas": []}))
            return
        cliente = self._devin_cliente()
        self._devin_emitir_config({"sessionId": cliente.sessao_id, "cwd": cliente.cwd, "opcoes": cliente.opcoes})
        if not cliente.sessao_id:
            cliente.preparar()

    def _devin_emitir_config(self, dados):
        from ..mind import devin as devin_cli
        atual = dados.get("cwd") or ""
        pastas = [{"valor": p, "rotulo": os.path.basename(p) or p} for p in devin_cli.pastas_recentes()]
        pastas += [{"valor": p, "rotulo": "↳ " + os.path.basename(p)} for p in devin_cli.subpastas(atual)]
        self.devin_cfg.emit(json.dumps({**dados, "pastas": pastas}, ensure_ascii=False))

    @Slot(str)
    def devin_pasta(self, caminho):
        """Troca a pasta de trabalho do Devin ("?" abre o seletor): a sessão recomeça nela."""
        if caminho == "?":
            from PySide6.QtWidgets import QFileDialog
            caminho = QFileDialog.getExistingDirectory(None, "Pasta de trabalho do Devin")
        if not caminho or not os.path.isdir(caminho):
            return
        self.app.apply_perms({"devin_cwd": os.path.normpath(caminho)})
        if self._devin is not None:
            self._devin.fechar()
            self._devin = None
            self.chat_fim.emit()
        self.devin_estado()

    @Slot(str)
    def devin_transferir(self, alvo):
        """"Continuar no Devin": terminal `devin -r` (mesma sessão) ou abrir o Devin Desktop."""
        if self._devin is None:
            return
        if alvo == "ide":
            if not self._devin.abrir_ide():
                self.erro.emit("Devin Desktop não encontrado neste PC.")
        else:
            if not self._devin.abrir_no_devin():
                self.erro.emit("Envie uma mensagem ao Devin antes — a sessão ainda não existe.")

    @Slot(int, str, str)
    def _chat_nuvem_recebido(self, operacao, texto, erro):
        if operacao != self._chat_nuvem_id or self._fechando:
            return
        self._finalizar_audio_espera_imagem()
        fallback, self._fallback_chat = getattr(self, "_fallback_chat", None), None
        if erro and fallback and fallback[0] and not self.offline:
            self._aviso_jorge(f"{erro[:180]} Usando o modelo local gratuito.", tom="alerta", falar=False)
            return self._ollama.chat_stream_async(fallback[0], fallback[1])
        if erro:
            self.erro.emit(erro)
        elif texto:
            self.token.emit(texto)
        else:
            self.erro.emit("O provedor remoto devolveu uma resposta vazia.")
        self.chat_fim.emit()

    @Slot()
    def abrir_spotify(self):
        """Botão do estado vazio da aba Música: abre o Spotify instalado; sem ele, o player da web."""
        for alvo in ("spotify:", "https://open.spotify.com"):
            try:
                os.startfile(alvo)
                return
            except OSError:
                continue

    @Slot()
    def cancelar_chat(self):
        self._chat_nuvem_id += 1
        self._finalizar_audio_espera_imagem()
        self._ollama.cancel_chat()
        self._voz.cancel()
        if self._devin is not None:
            self._devin.cancelar()
        # a resposta remota tardia é descartada sem chat_fim; sem isto a ilha ficava "pensando" para sempre
        self.chat_fim.emit()

    # ----- canais remotos: Telegram e WhatsApp chegam de fora -----

    def _novo_canal_telegram(self):
        from ..sense.telegram import canal_das_perms
        return canal_das_perms(self.app.perms, self.canal_mensagem.emit, self.canal_erro.emit)

    def _novo_canal_whatsapp(self):
        from ..sense.whatsapp_canal import canal_das_perms
        return canal_das_perms(self.app.perms, Path(self.app.paths.memory) / "whatsapp_canal",
                               self.canal_mensagem.emit, self.canal_qr.emit,
                               self.canal_status.emit, self.canal_erro.emit)

    def _sincronizar_canais(self):
        """Liga/desliga/reinicia os canais conforme as perms; no início e a cada hub_definir."""
        quer = {"telegram": bool(self.app.perms.get("telegram_ativo")
                                 and str(self.app.perms.get("telegram_token") or "").strip()),
                "whatsapp": bool(self.app.perms.get("whatsapp_canal"))}
        cfg = {"telegram": (str(self.app.perms.get("telegram_token")),
                          str(self.app.perms.get("telegram_chats"))),
               "whatsapp": ("baileys", str(self.app.perms.get("whatsapp_chats") or ""))}
        for nome, fabrica in (("telegram", self._novo_canal_telegram),
                              ("whatsapp", self._novo_canal_whatsapp)):
            atual = self._canais.get(nome)
            if not quer[nome]:
                if atual is not None:
                    atual.parar()
                    self._canais.pop(nome, None)
                    self._canais_cfg.pop(nome, None)
                continue
            if atual is not None and self._canais_cfg.get(nome) == cfg[nome]:
                continue
            if atual is not None:
                atual.parar()
            novo = fabrica()
            if novo is None:
                continue
            self._canais[nome] = novo
            self._canais_cfg[nome] = cfg[nome]
            novo.iniciar()

    def _canal_status(self, status):
        self._canais_info = {**self._canais_info, "whatsapp_status": str(status)[:40]}
        if status == "connected":
            self._canais_info = {**self._canais_info, "qr": "", "erro": ""}
        self._emitir_estado()

    def _canal_falhou(self, mensagem):
        self._canais_info = {**self._canais_info, "erro": str(mensagem)[:200]}
        self.erro.emit(str(mensagem)[:200])
        self._emitir_estado()

    def _canal_qr(self, dados, arte):
        """QR do WhatsApp: vai para o chat e para o Hub como arte ASCII escaneável pelo celular."""
        self._canais_info = {**self._canais_info, "qr": str(arte)[:6_000]}
        self._emitir_estado()
        self.chat_voz.emit(json.dumps(
            {"role": "assistant", "qr": arte,
             "texto": "Pareie o WhatsApp: no celular, Aparelhos conectados → Conectar aparelho, "
                      "e escaneie o QR abaixo."}, ensure_ascii=False))
        self.chat_fim.emit()
        self.mostrar_chat.emit()

    def _canal_mensagem(self, canal, remetente, alvo, texto, quer_voz=False):
        """Mensagem chegando de fora: vira turno da mente e a resposta volta ao canal."""
        texto, alvo = str(texto or "").strip()[:800], str(alvo or "").strip()
        if not texto or not alvo or canal not in self._canais or self._fechando:
            return
        remetente = str(remetente or canal).split("@")[0][:60]
        self._ultimo_alvo_remoto[canal] = alvo
        self._remoto = {"canal": canal, "alvo": alvo, "quer_voz": bool(quer_voz),
                        "partes": [], "aviso": "", "ate": time.monotonic() + 120, "entregue": False}
        self.chat_voz.emit(json.dumps({"role": "user", "texto": f"[{canal} · {remetente}] {texto}"},
                                      ensure_ascii=False))
        norm = normalizado(texto)
        if eh_piloto_parar(norm):
            self._remoto["aviso"] = self._piloto_parar()
            return self._canal_flush()
        objetivo = objetivo_piloto(texto)
        if objetivo is not None:
            self._remoto["aviso"] = self._iniciar_piloto(objetivo)
            return self._canal_flush()
        if eh_confirmacao(norm) or norm in CANCELA_REMOTA:
            pendente = self._whatsapp_pendente or self._plano_pendente or self._pendente_voz
            if pendente:
                self.confirmar_voz(eh_confirmacao(norm))
            else:
                self._remoto["aviso"] = ("Não há nada para confirmar." if eh_confirmacao(norm)
                                         else "Não há nada para cancelar.")
            return self._canal_flush()
        self._turno_do_canal = True
        try:
            self.enviar_chat("", json.dumps([{"role": "user", "content": texto}], ensure_ascii=False))
        finally:
            self._turno_do_canal = False
        QTimer.singleShot(90_000, self._remoto_expirar)

    def _remoto_token(self, texto):
        if self._remoto is not None and not self._remoto["entregue"]:
            self._remoto["partes"].append(str(texto))

    def _remoto_chat_voz(self, s):
        if self._remoto is None or self._remoto["entregue"]:
            return
        try:
            m = json.loads(s)
        except ValueError:
            return
        if m.get("role") == "assistant" and m.get("texto"):
            self._remoto["partes"].append(str(m["texto"]))

    def _remoto_erro(self, mensagem):
        if self._remoto is not None and not self._remoto["entregue"]:
            self._remoto["aviso"] = str(mensagem)

    def _remoto_fim(self):
        if self._remoto is not None and not self._remoto["entregue"]:
            self._canal_flush()

    def _remoto_expirar(self):
        """Rede de segurança: se nenhum chat_fim chegou, entrega o que foi coletado."""
        if self._remoto is not None and not self._remoto["entregue"]:
            self._canal_flush()

    def _canal_flush(self):
        remoto = self._remoto
        if remoto is None:
            return
        texto = "".join(remoto["partes"]).strip() or str(remoto["aviso"]).strip()
        remoto["entregue"] = True
        remoto["partes"].clear()
        if texto:
            self._canal_enviar(remoto, texto)

    def _canal_enviar(self, remoto, texto):
        canal = self._canais.get(remoto["canal"])
        texto = str(texto).strip()[:3500]
        if canal is None or not texto:
            return
        alvo, quer_voz, nome = remoto["alvo"], remoto.get("quer_voz"), remoto["canal"]

        def trabalhar():
            if quer_voz and nome == "telegram":
                try:
                    from ..sense import falar
                    genero = self._genero_voz()
                    if falar.motor_pronto(genero) and \
                            canal.enviar_voz(alvo, falar.sintetizar_escolha(texto[:600], genero)):
                        return
                except Exception:
                    pass
            canal.enviar(alvo, texto)

        threading.Thread(target=trabalhar, daemon=True, name="canal-envio").start()

    def _alvo_telegram(self):
        chats = [c.strip() for c in str(self.app.perms.get("telegram_chats") or "").split(",") if c.strip()]
        return self._ultimo_alvo_remoto.get("telegram") or (chats[0] if chats else "")

    def _telegram_agente(self, cfg):
        canal = self._canais.get("telegram")
        if canal is None:
            return "Canal Telegram desligado: ligue no Hub (aba Canais) com o token do bot."
        alvo = str(cfg.get("chat", "")).strip() or self._alvo_telegram()
        if not alvo:
            return "Não sei para quem mandar: fale comigo no Telegram uma vez ou liste o chat no Hub."
        texto = str(cfg.get("texto", "")).strip()[:3500]
        if not texto:
            return "Mandar o quê no Telegram?"
        return "Mandei no Telegram." if canal.enviar(alvo, texto) else "O Telegram não aceitou a mensagem."

    # ----- Modo Piloto: o Núcleo dirige a tela sozinho até concluir o objetivo -----

    def _iniciar_piloto(self, objetivo):
        """Devolve o texto do aviso; a thread só sobe se a perm `piloto` estiver ligada no Hub."""
        objetivo = str(objetivo or "").strip()[:300]
        if not objetivo:
            return "Diga o objetivo do piloto, tipo: 'piloto, abre o bloco de notas e escreve oi'."
        if not self.app.perms.get("piloto"):
            return "O Modo Piloto está desligado. Liga no Hub (grupo Outras) e me pede de novo."
        if self._piloto is not None and self._piloto.is_alive():
            return "O piloto já está rodando. 'Para o piloto' encerra ele."
        liberar_agente()               # limpa um Esc Esc antigo para não matar o laço no nascer
        # ferramentas e avisos mexem em objetos Qt: a thread do piloto os entrega à interface
        registro = construir_registro_completo(
            self, executor=lambda cfg: self._executar_cfg_piloto(cfg),
            niveis=self._niveis_agente())
        origem = self._remoto if self._remoto and not self._remoto["entregue"] else None
        piloto = piloto_mod.Piloto(
            objetivo, registro,
            observar=self._piloto_observar, perguntar=self._chamar_llm,
            ao_passo=lambda *a: self.na_ui.emit(lambda: self._piloto_passo(*a)),
            ao_fim=lambda r: self.na_ui.emit(lambda: self._piloto_fim(r, piloto, origem)),
            vigia=self._vigia)
        self._piloto = piloto
        self._vigia.zerar()
        self._timer_piloto.start(200)
        piloto.start()
        return (f"Piloto assumindo a tela: {objetivo}. "
                "Eu aviso a cada passo; 'para o piloto' ou Esc duas vezes encerra.")

    def _piloto_parar(self):
        piloto, self._piloto = self._piloto, None
        if piloto is not None:
            piloto.parar()
        if self._modo_piloto:
            self._modo_piloto = False
            self.modo_piloto.emit(False)
            return "Saí do modo piloto."
        return "Piloto parado." if piloto is not None else "Não tem piloto rodando."

    def _entrar_modo_piloto(self, objetivo="", no_chat=False):
        """A partir daqui, o que se fala vira ordem para o piloto, sem "Ok Núcleo"."""
        if not self.app.perms.get("piloto"):
            texto = "O Modo Piloto está desligado. Liga no Hub e me pede de novo."
        else:
            # curto e sem a frase de saída: enquanto ele fala, só o pedido de parar é ouvido
            texto = "Cuidado: agora eu mexo no seu PC. Esc duas vezes ou o mouse encerram."
            liberar_agente()
            self._modo_piloto = True
            self._modo_piloto_ate = time.monotonic() + PILOTO_OCIOSO_S
            self._armado_ate = self._conversa_ate = 0.0
            self._vigia.zerar()
            self._timer_piloto.start(200)
            self.modo_piloto.emit(True)
        if no_chat:
            self.chat_voz.emit(json.dumps({"role": "assistant", "texto": texto}, ensure_ascii=False))
        self._aviso_jorge(texto, tom="alerta")
        if objetivo and self._modo_piloto:
            self._aviso_jorge(self._iniciar_piloto(objetivo), falar=False)

    def _ordem_piloto(self, texto):
        """Fala sem "Ok Núcleo" dentro do modo: parar, perguntar ou dar o próximo objetivo."""
        log_module.log(f"[piloto] ouvi: {texto[:200]}")
        if eh_piloto_parar(texto) or normalizado(texto) in PARAR_CURTO:
            return self._aviso_jorge(self._piloto_parar())
        if eh_descanso(texto):
            return self._dormir_jorge()
        if self._piloto is not None and self._piloto.is_alive():
            return self._aviso_jorge("Ainda estou no pedido anterior.", falar=False)
        if eh_pergunta(texto):
            return self._perguntar_jorge(texto)
        self._modo_piloto_ate = time.monotonic() + PILOTO_OCIOSO_S
        self._aviso_jorge(self._iniciar_piloto(texto), falar=False)

    def _vigiar_piloto(self):
        rodando = self._piloto is not None and self._piloto.is_alive()
        if not (self._modo_piloto or rodando):
            return self._timer_piloto.stop()
        if self._modo_piloto:
            self.modo_piloto.emit(True)         # a página pode ter sido recarregada
        if rodando and self._piloto.agindo:
            return
        # fora do modo, mexer o mouse logo depois de digitar o pedido não é "parar"
        motivo = self._vigia.retomou(mouse=self._modo_piloto)
        if not motivo and self._modo_piloto and not rodando and time.monotonic() >= self._modo_piloto_ate:
            motivo = "Fiquei dois minutos sem ordens."
        if motivo:
            self._piloto_parar()
            self._aviso_jorge(f"{motivo} Saí do piloto.")

    @Slot(object)
    def _rodar_na_ui(self, funcao):
        if not self._fechando:
            funcao()

    def _na_ui(self, funcao, prazo=60):
        """Roda `funcao` na thread da interface e espera o resultado."""
        if threading.current_thread() is threading.main_thread():
            return funcao()
        feito, saida = threading.Event(), []

        def rodar():
            try:
                saida.append(funcao())
            except Exception as erro:
                saida.append(f"Falhou: {type(erro).__name__}")
            finally:
                feito.set()

        self.na_ui.emit(rodar)
        limite = time.monotonic() + prazo
        while not feito.wait(0.1):
            if self._fechando or time.monotonic() > limite:
                break
        return saida[0] if saida else "A interface não respondeu."

    def _piloto_observar(self):
        try:
            from ..sense import tela
            hwnd, titulo, processo = tela.janela_ativa()
            return tela.resumir(tela.ler_janela(hwnd), titulo, processo) or \
                "A janela ativa não expõe elementos para ler."
        except Exception as erro:
            return f"Não consegui ler a tela: {type(erro).__name__}"

    def _executar_cfg_piloto(self, cfg):
        """Mesmo despacho do plano: ferramentas sem Qt rodam na thread do piloto, as demais voltam."""
        return self._executar_cfg_em_thread(cfg)

    def _piloto_passo(self, nome, args, resultado):
        resumo_args = ", ".join(f"{k}={v}" for k, v in list(args.items())[:2])
        log_module.log(f"[piloto] passo {nome}({resumo_args[:120]}) → {str(resultado)[:140]}")
        self.chat_voz.emit(json.dumps(
            {"role": "assistant", "texto": f"piloto › {nome}({resumo_args}) → {str(resultado)[:140]}"},
            ensure_ascii=False))

    def _piloto_fim(self, resumo, piloto, origem=None):
        if self._piloto is not piloto:
            return                     # parado ou substituído: não mexe no piloto novo
        self._piloto = None
        log_module.log(f"[piloto] fim: {str(resumo)[:200]}")
        if self._modo_piloto:
            self._modo_piloto_ate = time.monotonic() + PILOTO_OCIOSO_S
            self._vigia.marcar()
        if origem is not None:         # quem pediu de fora recebe o fim uma vez, mesmo demorando
            if self._remoto is origem:
                self._remoto = None
            self._canal_enviar(origem, f"piloto › {resumo}")
        self.chat_voz.emit(json.dumps({"role": "assistant", "texto": f"piloto › {resumo}"},
                                      ensure_ascii=False))
        self.chat_fim.emit()           # dispara o flush do canal remoto que pediu o piloto
        self._aviso_jorge(str(resumo)[:LIMITE_BALAO])

    def _chamar_llm(self, mensagens):
        """Piloto: o passo precisa ser rápido — GLM medido ~7 s vs 20–47 s do NVIDIA; o do chat é a reserva."""
        provedor = "ollama" if self.offline else str(self.app.perms.get("provedor_llm", "glm"))
        ordem = [provedor] if provedor in ("glm", "ollama") else ["glm", provedor]
        tentou = False
        for p in ordem:
            resposta = self._llm_um(p, mensagens)
            if resposta:
                return resposta
            tentou = tentou or resposta is not None
        return "" if tentou else self._llm_um("ollama", mensagens) or ""      # nenhuma nuvem configurada

    def _llm_um(self, provedor, mensagens):
        """Uma tentativa num provedor; None se não estiver configurado, '' se falhar."""
        import json as _json
        import urllib.request
        from ..mind import glm, nuvem, nvidia
        from ..mind.ollama_local import OLLAMA_HOST
        try:
            if provedor == "glm" and glm.chave(self.app.perms):
                return glm.chat(mensagens, glm.modelo_texto(self.app.perms),
                                glm.chave(self.app.perms)) or ""
            if provedor == "nvidia" and nvidia.chave(self.app.perms):
                return nvidia.chat(mensagens, nvidia.modelo(self.app.perms),
                                   nvidia.chave(self.app.perms)) or ""
            if provedor == "openrouter" and nuvem.chave(self.app.perms):
                modelo = str(self.app.perms.get("openrouter_modelo") or "openrouter/free")
                return nuvem.chat(mensagens, modelo, nuvem.chave(self.app.perms)) or ""
            if provedor == "ollama":
                modelo = escolher_modelo(self._modelos, self._modelo_preferido)
                if not modelo:
                    return ""
                corpo = _json.dumps({"model": modelo, "messages": mensagens,
                                     "stream": False, "format": "json"}).encode("utf-8")
                pedido = urllib.request.Request(f"{OLLAMA_HOST}/api/chat", data=corpo,
                                                headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(pedido, timeout=60) as resposta:
                    return _json.loads(resposta.read().decode("utf-8")).get("message", {}).get("content", "") or ""
        except Exception as erro:
            log_module.log(f"[piloto] modelo falhou: {type(erro).__name__}")
            return ""

    @Slot(str, str)
    def falar_resposta(self, modelo, texto):
        """Voz do próprio modelo (lfm3) primeiro; se ele não falar, Kokoro; por último, voz do sistema."""
        self._ultimo_texto = str(texto)[:VOZ_MAX_CHARS]          # resposta longa: lê o começo, não minutos de áudio
        candidatos = [m for m in self._modelos if m != modelo]   # outro modelo instalado pode ter voz (ex.: lfm3-omni)
        if self._genero_voz() in falar_mod.EDGE_VOZES and self._falar_fixa(self._ultimo_texto):
            return                                                # voz online escolhida por você: é ela que fala
        if modelo or candidatos:
            self._ollama.speak_async(modelo or candidatos[0], self._ultimo_texto, candidatos)
        elif not self._falar_fixa(self._ultimo_texto):
            self._voz.speak(self._ultimo_texto)

    def _voz_de_reserva(self, _mensagem):
        """O modelo não conseguiu falar: tenta a voz fixa escolhida e, sem ela, a voz do sistema."""
        if self._falar_fixa(self._ultimo_texto):
            return
        self._voz_do_sistema(_mensagem)

    @Slot()
    def parar_audio(self):
        """Parada forçada: corta a fala na hora e cancela o que ainda estiver sendo sintetizado."""
        self._finalizar_audio_espera_imagem()
        self._ollama.cancel_speech()
        self._voz.cancel()
        sintetizador = getattr(self, "_sintetizador", None)
        if sintetizador is not None and sintetizador.isRunning():
            sintetizador.blockSignals(True)                      # o áudio que ainda chegar não toca
            sintetizador.requestInterruption()

    def _falar_fixa(self, texto):
        """Sintetiza com o Kokoro num worker; segue a mesma trilha (envelope + play_wav)."""
        anterior = getattr(self, "_sintetizador", None)
        if anterior is not None and anterior.isRunning():
            return True                                         # já falando com a voz fixa
        genero = self._genero_voz()
        if not texto or not falar_mod.motor_pronto(genero):
            return False
        self._sintetizador = falar_mod.Sintetizador(texto, genero, self)
        self._sintetizador.pronto.connect(self._envelope_fala)
        self._sintetizador.pronto.connect(self._voz.play_wav)
        self._sintetizador.erro.connect(self._voz_do_sistema)
        self._sintetizador.start()
        return True

    def _genero_voz(self):
        """'masculina' ou 'feminina' salvo em web_voz.json; padrão masculina."""
        try:
            return json.loads(self.carregar("voz") or "{}").get("genero", "masculina")
        except (AttributeError, ValueError):
            return "masculina"

    @Slot(result=str)
    def estado_voz_tts(self):
        return json.dumps({"pronto": falar_mod.disponivel() and falar_mod.pronto(),
                           "edge": falar_mod.edge_disponivel(),
                           "genero": self._genero_voz(),
                           "tamanho_mb": falar_mod.TAMANHO_MB})

    @Slot()
    def baixar_voz_tts(self):
        """Baixa o Kokoro (~330 MB) só quando você pede; o progresso vai para a ilha."""
        if getattr(self, "_baixador_tts", None) is not None and self._baixador_tts.isRunning():
            return
        self._baixador_tts = falar_mod.Baixador(self)
        self._baixador_tts.progresso.connect(self.tts_download)
        self._baixador_tts.concluido.connect(lambda: self.tts_estado.emit("pronto"))
        self._baixador_tts.erro.connect(self.tts_estado)
        self.tts_estado.emit("baixando")
        self._baixador_tts.start()

    def _envelope_fala(self, dados):
        env = envelope_wav(bytes(dados))
        if env:
            env["texto"] = getattr(self, "_ultimo_texto", "")    # legenda na ilha enquanto a voz toca
            self.envelope.emit(json.dumps(env))

    def _voz_do_sistema(self, _mensagem):
        """Falha da voz do LLM: fala o último texto com a voz do sistema, sem travar o chat."""
        self.erro.emit("Voz do modelo indisponível; usando a voz do sistema.")
        if self._ultimo_texto:
            self._voz.speak(self._ultimo_texto)

    # ----- arquivos gerados pela IA -----
    _MAX_ARQUIVO = 2_000_000

    def _aviso_sistema(self, texto):
        self.aviso.emit(json.dumps({"texto": texto, "origem": "sistema", "tom": "calmo"}))

    def _gravar_arquivo(self, alvo, conteudo):
        try:
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(str(conteudo)[: self._MAX_ARQUIVO], encoding="utf-8")
        except OSError as error:
            self._aviso_sistema(f"Não consegui salvar o arquivo: {error}")
            return
        self._aviso_sistema(f"Arquivo salvo em {alvo}")

    @Slot(str, str)
    def salvar_arquivo(self, nome, conteudo):
        """Baixa direto em ~/Downloads/Pestinha/ (sem diálogo), nome desduplicado."""
        if not self.app.perms.get("ia_arquivos", True):
            return
        nome = Path(str(nome)).name or "arquivo.txt"
        pasta = Path.home() / "Downloads" / "Pestinha"
        alvo = pasta / nome
        for i in range(1, 100):
            if not alvo.exists():
                break
            alvo = pasta / f"{alvo.stem}-{i}{alvo.suffix}"
        self._gravar_arquivo(alvo, conteudo)

    @Slot(str, str)
    def salvar_arquivo_como(self, nome, conteudo):
        """'Salvar como…': diálogo nativo para escolher onde o arquivo vai parar."""
        if not self.app.perms.get("ia_arquivos", True):
            return
        from PySide6.QtWidgets import QFileDialog
        nome = Path(str(nome)).name or "arquivo.txt"
        inicial = str(Path.home() / "Downloads" / "Pestinha" / nome)
        destino, _ = QFileDialog.getSaveFileName(None, "Salvar arquivo criado pela IA", inicial)
        if destino:
            self._gravar_arquivo(Path(destino), conteudo)

    # ----- voz de entrada -----
    @Slot()
    def ouvir(self):
        """Ouve uma fala pelo microfone e transcreve com o Parakeet local (como o Coucou)."""
        if not ouvir_mod.pronto():
            self.voz_modelo.emit("ausente")
            return
        if getattr(self, "_ouvinte", None) is not None and self._ouvinte.isRunning():
            self._ouvinte.requestInterruption()
            return
        self._ouvinte = ouvir_mod.Ouvinte(self)
        self._ouvinte.estado.connect(self.voz_estado)
        self._ouvinte.amostras.connect(self._receber_amostras)
        self._ouvinte.transcrito.connect(self.transcrito)
        self._ouvinte.erro.connect(self.erro)
        self._ouvinte.nivel.connect(self.voz_nivel)
        self._ouvinte.finished.connect(self._sincronizar_escuta)
        self._ouvinte.start()
        self._sincronizar_escuta()

    @Slot(result=str)
    def estado_modelo_voz(self):
        return json.dumps({"pronto": ouvir_mod.pronto(), "tamanho_mb": ouvir_mod.TAMANHO_MB})

    @Slot()
    def baixar_modelo_voz(self):
        """Baixa o Parakeet (~670 MB) só quando você pede; o progresso vai para a ilha."""
        if getattr(self, "_baixador", None) is not None and self._baixador.isRunning():
            return
        self._baixador = ouvir_mod.Baixador(self)
        self._baixador.progresso.connect(self.voz_download)
        self._baixador.concluido.connect(self._modelo_voz_pronto)
        self._baixador.erro.connect(self.voz_modelo)
        self.voz_modelo.emit("baixando")
        self._baixador.start()

    def _modelo_voz_pronto(self):
        self.voz_modelo.emit("pronto")

    # ----- áudio do sistema (loopback) -----
    @Slot(bool)
    def audio(self, ligado):
        self._audio_monitorando = bool(ligado)
        self._sincronizar_captura()
        if self._audio_monitorando:
            self.audio_estado.emit("ativo" if self._captura_conectada else "conectando")
        else:
            self.audio_estado.emit("parado")
