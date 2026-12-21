"""Envio WhatsApp: UIA em fases, com destinatário e texto confirmados antes de enviar."""
import sys
import json
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense import whatsapp  # noqa: E402


class UIWhatsappFalsa:
    def __init__(self, contatos=None, cabecalho="Ana Silva", rascunho=""):
        self.contatos = contatos if contatos is not None else ["Ana Silva"]
        self.cabecalho = cabecalho
        self.rascunho = rascunho
        self.selecionados = []
        self.envios = 0

    def abrir(self):
        return True

    def buscar_contatos(self, pedido):
        chave = whatsapp.normalizar(pedido)
        return [c for c in self.contatos if chave in whatsapp.normalizar(c)]

    def selecionar_contato(self, contato):
        self.selecionados.append(contato)
        self.cabecalho = contato
        return True

    def foto_contato(self, contato):
        return whatsapp._foto_do_contato(None)

    def fotos_contatos(self, nomes):
        return {str(n): whatsapp._foto_do_contato(None) for n in nomes}

    def contato_atual(self, esperado=None):
        return self.cabecalho

    def rascunho_atual(self):
        return self.rascunho

    def definir_rascunho(self, texto):
        self.rascunho = texto
        return True

    def enviar(self):
        self.envios += 1
        self.rascunho = ""
        return True


def test_preparar_um_contato_unico_deixa_texto_pronto_mas_nao_envia():
    ui = UIWhatsappFalsa()
    resultado = whatsapp.preparar("Ana", "Chego em 10 minutos.", ui=ui)
    assert resultado["status"] == "pronto"
    assert resultado["contato"] == "Ana Silva"
    assert resultado["mensagem"] == "Chego em 10 minutos."
    assert ui.rascunho == "Chego em 10 minutos."
    assert ui.envios == 0


def test_preparar_sem_resultado_nao_seleciona_nem_escreve():
    ui = UIWhatsappFalsa(contatos=["Bruna Costa"])
    resultado = whatsapp.preparar("Ana", "Oi", ui=ui)
    assert resultado["status"] == "nao_encontrado"
    assert ui.selecionados == [] and ui.rascunho == "" and ui.envios == 0


def test_preparar_contato_ambiguo_nao_escolhe_automaticamente():
    ui = UIWhatsappFalsa(contatos=["Ana Silva", "Ana Souza"])
    resultado = whatsapp.preparar("Ana", "Oi", ui=ui)
    assert resultado["status"] == "ambiguo"
    assert ui.selecionados == [] and ui.rascunho == "" and ui.envios == 0


def test_preparar_ambiguo_devolve_opcoes_de_nome_para_o_chat():
    ui = UIWhatsappFalsa(contatos=["Gabriel", "Gabriel Lucas Mercado Livre", "Gabriel Venturim"])
    resultado = whatsapp.preparar("Gabriel", "Mandei o arquivo.", ui=ui)
    assert resultado["status"] == "ambiguo"
    assert resultado["opcoes"] == ["Gabriel", "Gabriel Lucas Mercado Livre", "Gabriel Venturim"]
    assert ui.selecionados == [] and ui.rascunho == "" and ui.envios == 0


def test_previa_inclui_foto_quando_a_linha_entrega_recorte(monkeypatch):
    monkeypatch.setattr(whatsapp, "_foto_do_contato", lambda el: "data:image/png;base64,XX")
    assert whatsapp.preparar("Ana", "Oi", ui=UIWhatsappFalsa())["foto"] == "data:image/png;base64,XX"
    monkeypatch.setattr(whatsapp, "_foto_do_contato", lambda el: None)
    assert whatsapp.preparar("Ana", "Oi", ui=UIWhatsappFalsa())["foto"] is None


def test_ambiguo_inclui_mapa_de_fotos_das_opcoes(monkeypatch):
    ui = UIWhatsappFalsa(contatos=["Gabriel Silva", "Gabriel Venturim"])
    monkeypatch.setattr(whatsapp, "_foto_do_contato", lambda el: "data:image/png;base64,AA")
    resultado = whatsapp.preparar("Gabriel", "Oi", ui=ui)
    assert resultado["status"] == "ambiguo"
    assert resultado["fotos"] == {"Gabriel Silva": "data:image/png;base64,AA",
                                  "Gabriel Venturim": "data:image/png;base64,AA"}


def test_preparar_espera_a_conversa_e_o_rascunho_atualizarem():
    class UIAtrasada(UIWhatsappFalsa):
        def __init__(self):
            super().__init__()
            self.consultas_cabecalho = 0
            self.consultas_rascunho = 0
            self.aguarda_rascunho = False

        def contato_atual(self, esperado=None):
            self.consultas_cabecalho += 1
            return "" if self.consultas_cabecalho < 3 else self.cabecalho

        def rascunho_atual(self):
            self.consultas_rascunho += 1
            if self.aguarda_rascunho and self.consultas_rascunho < 3:
                return ""
            return self.rascunho

        def definir_rascunho(self, texto):
            self.aguarda_rascunho = True
            self.rascunho = texto
            return True

    ui = UIAtrasada()
    resultado = whatsapp.preparar("Ana", "Chego em 10 minutos.", ui=ui)
    assert resultado["status"] == "pronto"
    assert ui.consultas_cabecalho >= 3 and ui.consultas_rascunho >= 3
    assert ui.envios == 0


def test_busca_aguarda_resultados_estaveis_do_whatsapp():
    ui = object.__new__(whatsapp._WhatsAppUI)
    resultados = iter([[], ["Ana Silva"], ["Ana Silva"], ["Ana Silva"]])
    ui._campo_busca = lambda: object()
    ui._digitar = lambda campo, texto, confirmou=None: True
    ui._resultados_busca = lambda pedido: next(resultados)
    assert ui.buscar_contatos("Ana") == ["Ana Silva"]


def test_busca_aguarda_campo_de_pesquisa_aparecer():
    ui = object.__new__(whatsapp._WhatsAppUI)
    campos = iter([None, object()])
    resultados = iter([[], ["Ana Silva"], ["Ana Silva"]])
    ui._campo_busca = lambda: next(campos)
    ui._digitar = lambda campo, texto, confirmou=None: True
    ui._resultados_busca = lambda pedido: next(resultados)
    assert ui.buscar_contatos("Ana") == ["Ana Silva"]


def test_enviar_aguarda_um_botao_e_recusa_controles_duplicados():
    botao = object()
    valores = iter([[], [botao]])
    assert whatsapp._aguardar_unico(lambda: next(valores)) is botao
    assert whatsapp._aguardar_unico(lambda: [botao, object()]) is None


def test_preparar_aguarda_composer_ficar_acessivel():
    class UIComposerAtrasado(UIWhatsappFalsa):
        def __init__(self):
            super().__init__()
            self.leituras = 0

        def rascunho_atual(self):
            self.leituras += 1
            if self.leituras < 3:
                return None
            return self.rascunho

    ui = UIComposerAtrasado()
    resultado = whatsapp.preparar("Ana", "Oi", ui=ui)
    assert resultado["status"] == "pronto"
    assert ui.leituras >= 4
    assert ui.envios == 0


def test_enviar_aguarda_cabecalho_e_rascunho_depois_da_confirmacao():
    class UIConfirmaAtrasado(UIWhatsappFalsa):
        def __init__(self):
            super().__init__()
            self.cabecalho_leituras = 0
            self.rascunho_leituras = 0

        def contato_atual(self, esperado=None):
            self.cabecalho_leituras += 1
            return "" if self.cabecalho_leituras < 3 else self.cabecalho

        def rascunho_atual(self):
            self.rascunho_leituras += 1
            return None if self.rascunho_leituras < 3 else self.rascunho

    ui = UIConfirmaAtrasado()
    ui.rascunho = "Oi"
    resultado = whatsapp.enviar("Ana Silva", "Oi", ui=ui)
    assert resultado["status"] == "enviado"
    assert ui.cabecalho_leituras >= 3 and ui.rascunho_leituras >= 3
    assert ui.envios == 1


def test_preparar_nao_aceita_rascunho_diferente_somente_por_pontuacao():
    class UIPontuacaoDiferente(UIWhatsappFalsa):
        def definir_rascunho(self, texto):
            self.rascunho = texto + "!"
            return True

    ui = UIPontuacaoDiferente()
    resultado = whatsapp.preparar("Ana", "Oi", ui=ui)
    assert resultado["status"] == "rascunho_falhou"
    assert ui.rascunho == "Oi!"
    assert ui.envios == 0


def test_preparar_nao_deduplica_contatos_distintos_com_mesmo_nome():
    ui = UIWhatsappFalsa(contatos=["Ana Silva", "Ana Silva"])
    resultado = whatsapp.preparar("Ana Silva", "Oi", ui=ui)
    assert resultado["status"] == "ambiguo"
    assert ui.selecionados == [] and ui.rascunho == "" and ui.envios == 0


def test_preparar_nao_apaga_rascunho_ja_existente():
    ui = UIWhatsappFalsa(rascunho="Mensagem que eu já estava escrevendo")
    resultado = whatsapp.preparar("Ana", "Nova mensagem", ui=ui)
    assert resultado["status"] == "rascunho_existente"
    assert ui.rascunho == "Mensagem que eu já estava escrevendo"
    assert ui.envios == 0


def test_preparar_falha_com_clareza_quando_a_busca_nao_e_acessivel():
    class UIIndisponivel(UIWhatsappFalsa):
        def buscar_contatos(self, pedido):
            return None

    resultado = whatsapp.preparar("Ana", "Oi", ui=UIIndisponivel())
    assert resultado["status"] == "interface_indisponivel"
    assert "campo de busca" in resultado["texto"]


def test_adaptador_usa_a_fabrica_uia_do_modulo_tela(monkeypatch):
    from pestinha.sense import tela
    uia_falsa = object()
    monkeypatch.setattr(whatsapp._WhatsAppUI, "_achar_janela", staticmethod(lambda: 42))
    monkeypatch.setattr(tela, "_uia", lambda: uia_falsa)
    ui = whatsapp._WhatsAppUI()
    assert ui._iniciar_uia()
    assert ui.uia is uia_falsa


def test_uia_remove_apenas_copias_do_mesmo_runtime_id():
    class Elemento:
        def __init__(self, runtime_id):
            self.runtime_id = runtime_id

        def GetRuntimeId(self):
            return self.runtime_id

    primeiro, copia, mesmo_nome_outro_contato = Elemento([1, 2]), Elemento([1, 2]), Elemento([1, 3])
    controles = [(50007, "Ana Silva", primeiro), (50007, "Ana Silva", copia),
                 (50007, "Ana Silva", mesmo_nome_outro_contato)]
    unicos = whatsapp._unicos_por_runtime_id(controles)
    assert unicos == [controles[0], controles[2]]


def test_enviar_reconfere_conversa_e_rascunho_antes_de_clicar():
    ui = UIWhatsappFalsa()
    assert whatsapp.preparar("Ana", "Texto aprovado", ui=ui)["status"] == "pronto"
    ui.cabecalho = "Ana Souza"
    resultado = whatsapp.enviar("Ana Silva", "Texto aprovado", ui=ui)
    assert resultado["status"] == "conversa_alterada"
    assert ui.envios == 0


def test_enviar_so_clica_se_cabecalho_e_texto_coincidem():
    ui = UIWhatsappFalsa()
    assert whatsapp.preparar("Ana", "Texto aprovado", ui=ui)["status"] == "pronto"
    resultado = whatsapp.enviar("Ana Silva", "Texto aprovado", ui=ui)
    assert resultado["status"] == "enviado"
    assert ui.envios == 1


def test_enviar_recusa_rascunho_editado_apos_a_previa():
    ui = UIWhatsappFalsa()
    assert whatsapp.preparar("Ana", "Texto aprovado", ui=ui)["status"] == "pronto"
    ui.rascunho = "Texto alterado"
    resultado = whatsapp.enviar("Ana Silva", "Texto aprovado", ui=ui)
    assert resultado["status"] == "texto_alterado"
    assert ui.envios == 0


def _esperar(condicao, limite=3):
    from PySide6.QtWidgets import QApplication
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        QApplication.processEvents()
        if condicao():
            return True
        time.sleep(.02)
    return False


def _ponte(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    return _ponte_com_fluxo(tmp_path)


def test_voz_prepara_e_mostra_preview_sem_enviar_antes_do_confirmar(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    envios, chats = [], []
    ponte.chat_voz.connect(lambda s: chats.append(json.loads(s)))
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Ana Silva", "mensagem": m,
        "texto": f"Destinatário: Ana Silva\nMensagem: {m}"})
    monkeypatch.setattr(wa, "enviar", lambda c, m: envios.append((c, m)) or {"status": "enviado", "texto": "Enviado."})
    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo chego às 6")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    assert envios == []
    assert chats[-1]["whatsapp_confirma"] == {"contato": "Ana Silva", "mensagem": "chego às 6",
                                            "foto": None}
    assert avisos[-1]["confirmar"] is True
    ponte.shutdown()


def test_previa_vira_card_no_chat_e_abre_a_conversa(tmp_path, monkeypatch):
    """O card estruturado carrega destinatário, texto e foto; o chat abre sozinho, como na lista ambígua."""
    from pestinha.sense import whatsapp as wa
    app, ponte, _avisos = _ponte(tmp_path)
    chats, mostrados = [], []
    ponte.chat_voz.connect(lambda s: chats.append(json.loads(s)))
    ponte.mostrar_chat.connect(lambda: mostrados.append(True))
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Amiguitos", "mensagem": m,
        "foto": "data:image/png;base64,AA", "texto": "prévia"})
    ponte._executar_comando_voz("manda no WhatsApp para Amiguitos dizendo oi tudo bem")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    assert chats[-1]["whatsapp_confirma"] == {"contato": "Amiguitos", "mensagem": "oi tudo bem",
                                            "foto": "data:image/png;base64,AA"}
    assert mostrados == [True]
    ponte.shutdown()


def test_confirmar_envia_uma_vez_e_cancelar_nunca_envia(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    envios = []
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Ana Silva", "mensagem": m, "texto": "Prévia completa"})
    monkeypatch.setattr(wa, "enviar", lambda c, m: envios.append((c, m)) or {
        "status": "enviado", "texto": "Mensagem enviada para Ana Silva."})
    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo oi")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    ponte.confirmar_voz(False)
    assert envios == []
    assert "cancel" in avisos[-1]["texto"].lower()

    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo oi de novo")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    ponte._executar_comando_voz("sim")
    assert envios == []
    assert ponte._whatsapp_pendente is not None
    ponte.confirmar_voz(True)  # só o botão Confirmar dispara o envio
    assert _esperar(lambda: envios == [("Ana Silva", "oi de novo")])
    ponte.shutdown()


def test_confirmar_por_voz_eh_opt_in(tmp_path, monkeypatch):
    """I5: com whatsapp_voz_confirma ligado no hub, 'sim' envia; desligado (padrão), só o clique."""
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    envios = []
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Ana Silva", "mensagem": m, "texto": "Prévia completa"})
    monkeypatch.setattr(wa, "enviar", lambda c, m: envios.append((c, m)) or {
        "status": "enviado", "texto": "Enviado."})
    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo oi")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    ponte._executar_comando_voz("sim")                     # padrão desligado: não envia
    assert envios == [] and ponte._whatsapp_pendente is not None
    ponte.hub_definir("whatsapp_voz_confirma", "1")
    assert app.perms.get("whatsapp_voz_confirma") is True
    ponte._executar_comando_voz("sim")                     # opt-in ligado: a voz confirma
    assert _esperar(lambda: envios == [("Ana Silva", "oi")])
    assert ponte._whatsapp_pendente is None
    ponte.shutdown()


def test_confirmacao_expirada_descarta_envio(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    envios = []
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Ana Silva", "mensagem": m, "texto": "Prévia completa"})
    monkeypatch.setattr(wa, "enviar", lambda c, m: envios.append((c, m)) or {"status": "enviado", "texto": "Enviado."})
    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo oi")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    ponte._whatsapp_pendente["expira"] = time.monotonic() - 1
    ponte.confirmar_voz(True)
    assert envios == []
    assert ponte._whatsapp_pendente is None
    assert "expir" in avisos[-1]["texto"].lower()
    ponte.shutdown()


def test_novo_pedido_descarta_confirmacao_antiga(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, _avisos = _ponte(tmp_path)
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Ana Silva", "mensagem": m, "texto": "prévia"})
    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo oi")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    ponte._executar_comando_voz("outra pergunta")
    assert ponte._whatsapp_pendente is None
    ponte.shutdown()


def test_pedido_novo_durante_busca_invalida_a_preparacao_antiga(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, _avisos = _ponte(tmp_path)
    entrou, liberar = threading.Event(), threading.Event()

    def preparar(contato, mensagem):
        entrou.set()
        liberar.wait(2)
        return {"status": "pronto", "contato": "Ana Silva", "mensagem": mensagem, "texto": "prévia"}

    monkeypatch.setattr(wa, "preparar", preparar)
    monkeypatch.setattr(ponte, "_perguntar_jorge", lambda pergunta: None)
    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo oi")
    assert entrou.wait(1)
    ponte._executar_comando_voz("o que é uma estrela?")
    liberar.set()
    assert _esperar(lambda: not ponte._whatsapp_preparando)
    assert ponte._whatsapp_pendente is None
    ponte.shutdown()


def test_parar_agente_descarta_confirmacao_whatsapp(tmp_path, monkeypatch):
    from pestinha.automacao.ferramentas_agente import liberar_agente
    from pestinha.sense import whatsapp as wa
    app, ponte, _avisos = _ponte(tmp_path)
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Ana Silva", "mensagem": m, "texto": "prévia"})
    ponte._executar_comando_voz("manda no WhatsApp para Ana dizendo oi")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    ponte.parar_agente()
    assert ponte._whatsapp_pendente is None
    ponte.shutdown()
    liberar_agente()


def test_chat_digitado_mostra_status_de_preparacao_sem_dizer_que_ja_fez(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    chats = []
    ponte.chat_voz.connect(lambda s: chats.append(json.loads(s)))
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "pronto", "contato": "Ana Silva", "mensagem": m, "texto": "prévia"})
    ponte.enviar_chat("modelo", json.dumps([
        {"role": "user", "content": "manda no WhatsApp para Ana dizendo cheguei"}]))
    assert chats[-1]["texto"] == "Preparando mensagem para WhatsApp…"
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    assert avisos[-1]["confirmar"] is True
    ponte.shutdown()


def test_lista_ambiguo_permite_escolher_nome_e_prepara_sem_enviar(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    chats, envios, mostrados = [], [], []
    ponte.chat_voz.connect(lambda s: chats.append(json.loads(s)))
    ponte.mostrar_chat.connect(lambda: mostrados.append(True))
    monkeypatch.setattr(wa, "preparar", lambda c, m: (
        {"status": "ambiguo", "contato": c, "mensagem": m,
         "opcoes": ["Gabriel", "Gabriel Lucas Mercado Livre", "Gabriel Venturim"],
         "fotos": {"Gabriel": None, "Gabriel Lucas Mercado Livre": None,
                   "Gabriel Venturim": "data:image/png;base64,AA"}, "texto": "Qual Gabriel?"}
        if c == "Gabriel" else
        {"status": "pronto", "contato": "Gabriel Venturim", "mensagem": m, "texto": "Prévia pronta"}))
    monkeypatch.setattr(wa, "enviar", lambda c, m: envios.append((c, m)) or {"status": "enviado"})
    ponte._executar_comando_voz("manda no WhatsApp para Gabriel dizendo cheguei")
    assert _esperar(lambda: ponte._whatsapp_escolha_pendente is not None)
    lista = chats[-1]
    assert lista["whatsapp_opcoes"] == ["Gabriel", "Gabriel Lucas Mercado Livre", "Gabriel Venturim"]
    assert lista["whatsapp_fotos"]["Gabriel Venturim"] == "data:image/png;base64,AA"
    assert mostrados == [True]
    assert avisos[-1]["confirmar"] is False
    ponte.selecionar_contato_whatsapp(lista["whatsapp_token"], 2)
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    assert ponte._whatsapp_pendente["contato"] == "Gabriel Venturim"
    assert ponte._whatsapp_pendente["mensagem"] == "cheguei"
    assert envios == []
    ponte.shutdown()


def test_opcao_whatsapp_antiga_nao_seleciona_contato(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    monkeypatch.setattr(wa, "preparar", lambda c, m: {
        "status": "ambiguo", "contato": c, "mensagem": m,
        "opcoes": ["Gabriel Silva", "Gabriel Costa"], "texto": "Qual Gabriel?"})
    ponte._executar_comando_voz("manda no WhatsApp para Gabriel dizendo oi")
    assert _esperar(lambda: ponte._whatsapp_escolha_pendente is not None)
    token = ponte._whatsapp_escolha_pendente["token"]
    ponte._whatsapp_escolha_pendente = None
    ponte.selecionar_contato_whatsapp(token, 0)
    assert ponte._whatsapp_pendente is None and not ponte._whatsapp_preparando
    assert "expir" in avisos[-1]["texto"].lower() or "ativa" in avisos[-1]["texto"].lower()
    ponte.shutdown()


def test_contato_da_lista_tambem_pode_ser_escolhido_por_voz(tmp_path, monkeypatch):
    from pestinha.sense import whatsapp as wa
    app, ponte, avisos = _ponte(tmp_path)
    preparacoes, perguntas = [], []

    def preparar(contato, mensagem):
        preparacoes.append((contato, mensagem))
        if len(preparacoes) == 1:
            return {"status": "ambiguo", "contato": contato, "mensagem": mensagem,
                    "opcoes": ["Gabriel Silva", "Gabriel Venturim"], "texto": "Qual Gabriel?"}
        return {"status": "pronto", "contato": contato, "mensagem": mensagem, "texto": "Prévia pronta"}

    monkeypatch.setattr(wa, "preparar", preparar)
    monkeypatch.setattr(ponte, "_perguntar_jorge", lambda c, *a, **k: perguntas.append(c))
    ponte._executar_comando_voz("manda no WhatsApp para Gabriel dizendo cheguei")
    assert _esperar(lambda: ponte._whatsapp_escolha_pendente is not None)
    ponte._executar_comando_voz("Gabriel Venturim")
    assert _esperar(lambda: ponte._whatsapp_pendente is not None)
    assert preparacoes == [("Gabriel", "cheguei"), ("Gabriel Venturim", "cheguei")]
    assert perguntas == []
    ponte.shutdown()


def test_chat_whatsapp_usa_botoes_de_nome_texto_sem_html_dinamico():
    js = (ROOT / "pestinha" / "ui" / "web" / "ilha.js").read_text(encoding="utf-8")
    assert "whatsapp_opcoes" in js and "selecionar_contato_whatsapp" in js
    assert "rotulo.textContent = nome" in js


def test_contato_da_linha_remove_hora_e_dia_do_titulo():
    assert whatsapp._contato_da_linha("Amiguitos 06:12") == "Amiguitos"
    assert whatsapp._contato_da_linha("Gabriel Bispo sexta-feira") == "Gabriel Bispo"
    assert whatsapp._contato_da_linha("Raphael Requiph 11/12/2026") == "Raphael Requiph"
    assert whatsapp._contato_da_linha("Ana Ontem") == "Ana"
    assert whatsapp._contato_da_linha("Ana 6:12 PM") == "Ana"
    assert whatsapp._contato_da_linha("Conversa silenciada") == ""


class _Ret:
    def __init__(self, l, t, r, b):
        self.left, self.top, self.right, self.bottom = l, t, r, b


class _El:
    def __init__(self, rid, rect):
        self.rid, self.CurrentBoundingRectangle = rid, _Ret(*rect)

    def GetRuntimeId(self):
        return (self.rid,)


def test_linhas_da_lista_usam_o_titulo_e_nao_a_previa_da_mensagem():
    ui = object.__new__(whatsapp._WhatsAppUI)
    externa = _El(1, (99, 225, 468, 302))
    titulo = _El(3, (185, 238, 443, 263))
    outra = _El(4, (99, 301, 468, 378))
    titulo2 = _El(6, (185, 314, 443, 339))
    ui._elementos = lambda *a: [
        (50029, "Amiguitos 06:12 Gabriel : https://x.test", externa), (50029, "Amiguitos 06:12", titulo),
        (50029, "Gabriel Bispo sexta-feira 👍", outra), (50029, "Gabriel Bispo sexta-feira", titulo2),
    ]
    assert [c for c, _ in ui._linhas_conversa()] == ["Amiguitos", "Gabriel Bispo"]
    assert ui._resultados_busca("gabriel") == ["Gabriel Bispo"]
    assert dict(ui._linhas_conversa())["Gabriel Bispo"] is outra


def test_digitar_recusa_quando_o_foco_nao_e_comprovado(monkeypatch):
    ui = object.__new__(whatsapp._WhatsAppUI)
    ui._focar = lambda elemento, estrategia="uia": False
    enviadas = []
    monkeypatch.setattr(whatsapp, "_enviar_teclas", lambda *a, **k: enviadas.append(a))
    assert ui._digitar(object(), "oi") is False
    assert enviadas == []


def test_digitar_nao_aceita_quebra_de_linha_que_enviaria_a_mensagem(monkeypatch):
    ui = object.__new__(whatsapp._WhatsAppUI)
    ui._focar = lambda elemento, estrategia="uia": True
    enviadas = []
    monkeypatch.setattr(whatsapp, "_enviar_teclas", lambda *a, **k: enviadas.append(a))
    assert ui._digitar(object(), "oi\ntudo") is False and enviadas == []
    assert whatsapp.preparar("Ana", "oi\ntudo", ui=UIWhatsappFalsa())["status"] == "mensagem_invalida"


def test_codigos_utf16_cobrem_emoji_com_par_substituto():
    assert whatsapp._codigos_utf16("a") == [97]
    assert len(whatsapp._codigos_utf16("👍")) == 2


def test_digitar_tenta_as_estrategias_de_foco_ate_o_texto_ser_confirmado(monkeypatch):
    ui = object.__new__(whatsapp._WhatsAppUI)
    estrategias, teclas = [], []
    ui._focar = lambda elemento, estrategia="uia": estrategias.append(estrategia) or True
    monkeypatch.setattr(whatsapp, "_enviar_teclas", lambda *a, **k: teclas.append((a, k)))
    monkeypatch.setattr(whatsapp.time, "sleep", lambda s: None)
    clock = iter(range(0, 1000))
    monkeypatch.setattr(whatsapp.time, "monotonic", lambda: next(clock) / 10)
    assert ui._digitar(object(), "oi", lambda: len(estrategias) == 3) is True
    assert estrategias == ["uia", "ancora", "clique"]


def test_preparar_e_enviar_devolvem_o_foco_para_a_janela_anterior(monkeypatch):
    """Depois de mexer no WhatsApp, a janela que o usuário usava volta ao primeiro plano."""
    ui = UIWhatsappFalsa()
    ui.hwnd = 999
    chamadas = []
    monkeypatch.setattr(whatsapp, "_janela_em_frente", lambda excluir=0: 1234)
    monkeypatch.setattr(whatsapp, "_devolver_tela", lambda u, a: chamadas.append((u, a)))
    assert whatsapp.preparar("Ana", "Oi", ui=ui)["status"] == "pronto"
    assert whatsapp.enviar("Ana Silva", "Oi", ui=ui)["status"] == "enviado"
    assert chamadas == [(ui, 1234), (ui, 1234)]


def test_falha_na_preparacao_tambem_devolve_o_foco(monkeypatch):
    """Mesmo quando a preparação falha no meio, o foco volta para a janela anterior."""
    ui = UIWhatsappFalsa()
    ui.hwnd = 999
    chamadas = []
    monkeypatch.setattr(whatsapp, "_janela_em_frente", lambda excluir=0: 1234)
    monkeypatch.setattr(whatsapp, "_devolver_tela", lambda u, a: chamadas.append((u, a)))
    assert whatsapp.preparar("Ninguém", "Oi", ui=ui)["status"] == "nao_encontrado"
    assert chamadas == [(ui, 1234)]


def test_transporte_web_prepara_sem_usar_uia_e_cancelar_nao_chama_envio(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from pestinha.sense import whatsapp as wa

    _app, ponte, avisos = _ponte(tmp_path)
    _app.perms["whatsapp_transporte"] = "web"
    preparacoes, envios = [], []
    ponte.whatsapp_web = SimpleNamespace(
        prepare_requested=SimpleNamespace(emit=lambda *args: preparacoes.append(args)),
        send_requested=SimpleNamespace(emit=lambda *args: envios.append(args)),
    )
    monkeypatch.setattr(wa, "preparar", lambda *_: pytest.fail("Web transport called Desktop UIA"))
    ponte._pedir_whatsapp({"contato": "Ana Silva", "mensagem": "Oi"})
    assert preparacoes and preparacoes[0][1:] == ("Ana Silva", "Oi")
    operacao = preparacoes[0][0]
    ponte._whatsapp_preparado(json.dumps({
        "operacao": operacao, "transporte": "web", "status": "pronto",
        "contato": "Ana Silva", "mensagem": "Oi", "texto": "prévia",
    }))
    assert ponte._whatsapp_pendente["transporte"] == "web"
    ponte.confirmar_voz(False)
    assert envios == []
    assert avisos[-1]["confirmar"] is False
    ponte.shutdown()


def test_transporte_web_so_emite_envio_apos_confirmacao_explicita(tmp_path):
    from types import SimpleNamespace

    _app, ponte, _avisos = _ponte(tmp_path)
    envios = []
    ponte.whatsapp_web = SimpleNamespace(
        prepare_requested=SimpleNamespace(emit=lambda *_: None),
        send_requested=SimpleNamespace(emit=lambda *args: envios.append(args)),
    )
    ponte._whatsapp_operacao = 17
    ponte._whatsapp_pendente = {
        "contato": "Ana Silva", "mensagem": "Oi", "transporte": "web",
        "expira": time.monotonic() + 90,
    }
    ponte.confirmar_voz(True)
    assert envios == [(17, "Ana Silva", "Oi")]
    ponte.shutdown()


def test_whatsapp_web_aceita_somente_origem_https_exata():
    from pestinha.sense import whatsapp_web

    assert whatsapp_web.origem_confiavel("https://web.whatsapp.com/")
    assert whatsapp_web.origem_confiavel("https://web.whatsapp.com/send?phone=1")
    assert not whatsapp_web.origem_confiavel("http://web.whatsapp.com/")
    assert not whatsapp_web.origem_confiavel("https://web.whatsapp.com.attacker.test/")
    assert not whatsapp_web.origem_confiavel("https://attacker.test/web.whatsapp.com")


def test_whatsapp_web_valida_destinatario_e_mensagem():
    from pestinha.sense import whatsapp_web

    assert whatsapp_web.validar_pedido(" Ana Silva ", " Oi ") == {
        "status": "pronto", "contato": "Ana Silva", "mensagem": "Oi",
    }
    assert whatsapp_web.validar_pedido("", "Oi")["status"] == "contato_invalido"
    assert whatsapp_web.validar_pedido("Ana", "")["status"] == "mensagem_invalida"
    assert whatsapp_web.validar_pedido("Ana", "Oi\nagora")["status"] == "mensagem_invalida"
    assert whatsapp_web.validar_pedido("Ana", "x" * 4001)["status"] == "mensagem_invalida"


def test_recorte_do_avatar_converte_pixels_fisicos_em_logicos():
    from types import SimpleNamespace
    r = SimpleNamespace(left=300, top=200, right=700, bottom=280)
    x, y, lado = whatsapp._recorte_avatar(r, 1.0)
    assert (x, y) == (314, 200 + (80 - lado) // 2) and 24 <= lado <= 44
    x15, y15, lado15 = whatsapp._recorte_avatar(r, 1.5)    # tela a 150%: UIA físico, Qt lógico
    assert (x15, y15, lado15) == (round(314 / 1.5), round(y / 1.5), round(lado / 1.5))
    assert whatsapp._recorte_avatar(r, 0)[0] == 314         # dpr inválido não divide por zero


def test_timer_grosso_antes_do_prazo_reagenda_em_vez_de_perder_a_expiracao(tmp_path):
    app, ponte, avisos = _ponte(tmp_path)
    ponte._whatsapp_pendente = {"contato": "Ana", "mensagem": "oi", "transporte": "desktop",
                                "expira": time.monotonic() + 5}
    ponte._expirar_whatsapp()                  # QTimer disparou ~5% cedo
    assert ponte._whatsapp_pendente is not None        # ainda válida
    assert ponte._timer_whatsapp.isActive()             # e o prazo restante foi reagendado
    ponte._whatsapp_pendente["expira"] = time.monotonic() - 1
    ponte._expirar_whatsapp()
    assert ponte._whatsapp_pendente is None
    assert "expirou" in avisos[-1]["texto"].lower()
    ponte.shutdown()
