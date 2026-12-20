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
    assert "Ana Silva" in chats[-1]["texto"] and "chego às 6" in chats[-1]["texto"]
    assert avisos[-1]["confirmar"] is True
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
         "opcoes": ["Gabriel", "Gabriel Lucas Mercado Livre", "Gabriel Venturim"], "texto": "Qual Gabriel?"}
        if c == "Gabriel" else
        {"status": "pronto", "contato": "Gabriel Venturim", "mensagem": m, "texto": "Prévia pronta"}))
    monkeypatch.setattr(wa, "enviar", lambda c, m: envios.append((c, m)) or {"status": "enviado"})
    ponte._executar_comando_voz("manda no WhatsApp para Gabriel dizendo cheguei")
    assert _esperar(lambda: ponte._whatsapp_escolha_pendente is not None)
    lista = chats[-1]
    assert lista["whatsapp_opcoes"] == ["Gabriel", "Gabriel Lucas Mercado Livre", "Gabriel Venturim"]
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
