"""Laço do agente: executa um plano de ferramentas, respeitando o nível de permissão de cada uma."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.automacao.ferramentas_agente import Registro, executar_plano  # noqa: E402
from tests.test_jorge_voz import _ponte_com_fluxo, esperar_ate  # noqa: E402


def _registro():
    reg = Registro()
    reg.adicionar("consultar", "Lê um valor.", "livre", lambda **kw: {"valor": 42})
    reg.adicionar("abrir", "Abre um app.", "pergunta_uma_vez", lambda **kw: {"aberto": kw.get("app")})
    reg.adicionar("apagar", "Apaga algo.", "sempre", lambda **kw: {"apagado": True})
    return reg


def test_ferramenta_livre_roda_sem_perguntar():
    chamadas = []
    resultados = executar_plano(_registro(), [{"ferramenta": "consultar", "args": {}}],
                                pedir_permissao=lambda nome, nivel: chamadas.append(nome) or False)
    assert resultados == [{"ferramenta": "consultar", "ok": True, "resultado": {"valor": 42}}]
    assert chamadas == []


def test_ferramenta_com_permissao_so_roda_se_aprovada():
    negada = executar_plano(_registro(), [{"ferramenta": "abrir", "args": {"app": "calc"}}],
                            pedir_permissao=lambda nome, nivel: False)
    assert negada[0]["ok"] is False and negada[0]["motivo"] == "sem permissão"
    aprovada = executar_plano(_registro(), [{"ferramenta": "abrir", "args": {"app": "calc"}}],
                              pedir_permissao=lambda nome, nivel: True)
    assert aprovada[0]["ok"] is True


def test_ferramenta_desconhecida_e_recusada_e_o_laco_tem_limite():
    resultado = executar_plano(_registro(), [{"ferramenta": "inventada", "args": {}}],
                               pedir_permissao=lambda nome, nivel: True)
    assert resultado[0]["ok"] is False and resultado[0]["motivo"] == "ferramenta desconhecida"
    muitos = [{"ferramenta": "consultar", "args": {}}] * 20
    assert len(executar_plano(_registro(), muitos, pedir_permissao=lambda n, v: True, limite=5)) == 5


def test_permissao_sempre_pergunta_mesmo_depois_de_aprovada_uma_vez():
    perguntas = []
    reg = _registro()
    passos = [{"ferramenta": "apagar", "args": {}}, {"ferramenta": "apagar", "args": {}}]
    executar_plano(reg, passos, pedir_permissao=lambda nome, nivel: perguntas.append(nome) or True)
    assert perguntas == ["apagar", "apagar"]


def test_ferramentas_de_consulta_reais_do_app(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    from pestinha.automacao.ferramentas_agente import construir_registro
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte._pedidos_nao_atendidos.append("envia o relatório")
    ponte._registrar_auditoria({"acao": "musica", "comando": "tocar_pausar"}, "Pronto")
    reg = construir_registro(ponte)
    assert {"listar_funcoes", "ver_auditoria", "pedidos_anotados", "musica_atual"} <= set(reg.nomes())
    assert reg.obter("ver_auditoria")["nivel"] == "livre"
    res = executar_plano(reg, [{"ferramenta": "pedidos_anotados"}, {"ferramenta": "ver_auditoria"},
                               {"ferramenta": "listar_funcoes"}], pedir_permissao=lambda n, v: False)
    assert all(r["ok"] for r in res)
    assert res[0]["resultado"] == ["envia o relatório"]
    assert res[1]["resultado"][-1]["acao"] == "musica"
    assert "musica" in res[2]["resultado"]
    ponte.shutdown()


def test_ferramentas_de_acao_tem_permissao_certa(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    chamadas = []
    reg = construir_registro_completo(ponte, executor=lambda cfg: chamadas.append(cfg) or "feito")
    assert reg.obter("musica_controlar")["nivel"] == "livre"
    assert reg.obter("abrir_app")["nivel"] == "pergunta_uma_vez"
    assert reg.obter("fechar_app")["nivel"] == "sempre"
    res = executar_plano(reg, [{"ferramenta": "musica_controlar", "args": {"comando": "proxima"}}],
                         pedir_permissao=lambda n, v: False)
    assert res[0]["ok"] is True and chamadas == [{"acao": "musica", "comando": "proxima"}]
    ponte.shutdown()


def test_plano_do_modelo_vira_passos_validos():
    from pestinha.automacao.ferramentas_agente import plano_do_modelo
    texto = '{"passos": [{"ferramenta": "musica_controlar", "args": {"comando": "proxima"}}, {"ferramenta": "inventada"}]}'
    passos = plano_do_modelo(texto)
    assert passos == [{"ferramenta": "musica_controlar", "args": {"comando": "proxima"}}, {"ferramenta": "inventada", "args": {}}]
    assert plano_do_modelo("não é json") == []


def test_plano_roda_livres_e_para_no_passo_que_pede_permissao(tmp_path, monkeypatch):
    from tests.test_jorge_voz import _ponte_com_fluxo
    from pestinha.automacao.ferramentas_agente import construir_registro_completo, executar_plano_com_pausa
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    feitos = []
    reg = construir_registro_completo(ponte, executor=lambda cfg: feitos.append(cfg) or "ok")
    passos = [{"ferramenta": "musica_controlar", "args": {"comando": "proxima"}},
              {"ferramenta": "fechar_app", "args": {"app": "calculadora"}},
              {"ferramenta": "musica_controlar", "args": {"comando": "anterior"}}]
    resultados, pendente = executar_plano_com_pausa(reg, passos)
    assert feitos == [{"acao": "musica", "comando": "proxima"}]
    assert pendente and pendente[0]["ferramenta"] == "fechar_app" and len(pendente) == 2
    resultados2, pendente2 = executar_plano_com_pausa(reg, pendente, aprovar=True)
    assert pendente2 == [] and feitos[-2:] == [{"acao": "fechar_app", "app": "calculadora"}, {"acao": "musica", "comando": "anterior"}]
    ponte.shutdown()


def test_prompt_de_plano_lista_so_ferramentas_registradas(tmp_path):
    from tests.test_jorge_voz import _ponte_com_fluxo
    from pestinha.automacao.ferramentas_agente import construir_registro_completo, prompt_plano
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    reg = construir_registro_completo(ponte, executor=lambda cfg: "ok")
    mensagens = prompt_plano("pausa a música e lista as funções", reg)
    texto = " ".join(m["content"] for m in mensagens)
    assert "musica_controlar" in texto and "listar_funcoes" in texto and '"passos"' in texto
    assert mensagens[-1] == {"role": "user", "content": "pausa a música e lista as funções"}
    ponte.shutdown()


def test_validar_cfg_recusa_opcao_fora_do_catalogo():
    from pestinha.automacao.ferramentas_agente import validar_cfg
    assert validar_cfg({"acao": "hub_alternar", "funcao": "inventada", "valor": "true"}) is not None
    assert validar_cfg({"acao": "hub_alternar", "funcao": "travessuras", "valor": "true"}) is None
    assert validar_cfg({"acao": "abrir_app", "app": ""}) is not None
    assert validar_cfg({"acao": "apagar_tudo"}) is not None


PLANO_MUSICA_E_FECHAR = ('{"passos": [{"ferramenta": "musica_controlar", "args": {"comando": "proxima"}}, '
                         '{"ferramenta": "fechar_app", "args": {"app": "calculadora"}}]}')


def test_plano_executa_o_livre_e_pede_confirmacao_no_balao(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._plano_recebido("pula a música e fecha a calculadora", PLANO_MUSICA_E_FECHAR)
    assert ponte._plano_pendente is not None
    assert avisos[-1]["confirmar"] is True and "aplicativo" in avisos[-1]["texto"].lower()
    ponte.shutdown()


def test_confirmar_no_balao_continua_o_plano(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._plano_recebido("pula a música e fecha a calculadora", PLANO_MUSICA_E_FECHAR)
    ponte.confirmar_voz(True)
    assert ponte._plano_pendente is None
    # o plano roda numa thread e a resposta volta pelo sinal na_ui
    assert esperar_ate(lambda: avisos[-1].get("confirmar") is False)
    ponte.shutdown()


def test_cancelar_no_balao_descarta_o_plano(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._plano_recebido("pula a música e fecha a calculadora", PLANO_MUSICA_E_FECHAR)
    ponte.confirmar_voz(False)
    assert ponte._plano_pendente is None and avisos[-1]["texto"] == "Cancelado."
    ponte.shutdown()


def test_plano_invalido_vira_pedido_anotado(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._plano_recebido("faz algo estranho", "não é json")
    assert "faz algo estranho" in ponte._pedidos_nao_atendidos
    assert ponte._plano_pendente is None
    ponte.shutdown()


def test_parada_de_emergencia_impede_os_proximos_passos():
    from pestinha.automacao.ferramentas_agente import parar_agente, liberar_agente
    feitos = []
    reg = Registro()
    reg.adicionar("contar", "Conta.", "livre", lambda: feitos.append(1) or "ok")
    parar_agente()
    try:
        resultados = executar_plano(reg, [{"ferramenta": "contar", "args": {}}] * 3, pedir_permissao=lambda n, v: True)
    finally:
        liberar_agente()
    assert feitos == [] and all(r["motivo"] == "parado" for r in resultados)
    assert len(executar_plano(reg, [{"ferramenta": "contar", "args": {}}], pedir_permissao=lambda n, v: True)) == 1


def test_parar_no_chat_para_o_plano_e_avisa(tmp_path):
    from pestinha.automacao.ferramentas_agente import PARADA, liberar_agente
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    ponte._plano_pendente = (None, [{"ferramenta": "x", "args": {}}], "pedido")
    ponte.parar_agente()
    try:
        assert PARADA.is_set() and ponte._plano_pendente is None
        assert avisos[-1]["texto"] == "Parei tudo."
    finally:
        liberar_agente()
    ponte.shutdown()


def test_plano_mostra_a_previa_e_nada_roda_antes_da_confirmacao(tmp_path):
    app, ponte, avisos = _ponte_com_fluxo(tmp_path)
    feitos = []
    ponte._executar_cfg_plano = lambda cfg: feitos.append(cfg) or "ok"
    ponte._plano_recebido("pula a música e fecha a calculadora", PLANO_MUSICA_E_FECHAR)
    assert feitos == [] and avisos[-1]["confirmar"] is True
    assert avisos[-1]["texto"].startswith("Vou fazer:")
    ponte.confirmar_voz(True)
    assert len(feitos) == 2 and ponte._plano_pendente is None
    ponte.shutdown()


def test_niveis_do_agente_sao_editaveis_pelo_hub(tmp_path):
    import json
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte.hub_definir("agente_niveis", json.dumps({"fechar_app": "livre", "abrir_app": "inventado", "nao_existe": "livre"}))
    niveis = ponte._niveis_agente()
    assert niveis == {"fechar_app": "livre"}
    reg = construir_registro_completo(ponte, executor=lambda cfg: "ok", niveis=niveis)
    assert reg.obter("fechar_app")["nivel"] == "livre"
    assert reg.obter("abrir_app")["nivel"] == "pergunta_uma_vez"
    ponte.shutdown()


def test_ferramenta_abrir_aba_chega_a_pagina(tmp_path):
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    recebidas = []
    ponte.abrir_aba.connect(recebidas.append)
    reg = construir_registro_completo(ponte, executor=ponte._executar_cfg_plano)
    assert reg.obter("abrir_aba")["nivel"] == "livre"
    assert "notas" in ponte._executar_cfg_plano({"acao": "abrir_aba", "aba": "notas"})
    assert recebidas == ["notas"]
    recusada = ponte._executar_cfg_plano({"acao": "abrir_aba", "aba": "inexistente"})
    assert recebidas == ["notas"] and "aba" in recusada.lower()
    ponte.shutdown()


def test_agente_anota_e_le_as_notas(tmp_path):
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    from pestinha.compacta import notas
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    arquivo = Path(app.paths.memory) / "notas.md"
    assert construir_registro_completo(ponte, executor=ponte._executar_cfg_plano).obter("notas_anotar")["nivel"] == "pergunta_uma_vez"
    assert "Anotei" in ponte._executar_cfg_plano({"acao": "notas_anotar", "texto": "comprar pão"})
    assert "comprar pão" in notas.ler(arquivo)
    ponte._executar_cfg_plano({"acao": "notas_anotar", "texto": "ligar pro Pedro"})
    lido = ponte._executar_cfg_plano({"acao": "notas_ler"})
    assert "comprar pão" in lido and "ligar pro Pedro" in lido
    assert "Diga" in ponte._executar_cfg_plano({"acao": "notas_anotar", "texto": "  "})
    ponte.shutdown()


def test_agente_cria_evento_no_calendario(tmp_path):
    import json
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    assert construir_registro_completo(ponte, executor=ponte._executar_cfg_plano).obter("evento_criar")["nivel"] == "pergunta_uma_vez"
    assert "Marquei" in ponte._executar_cfg_plano({"acao": "evento_criar", "texto": "reunião amanhã às 15h"})
    itens = json.loads((Path(app.paths.memory) / "lembretes.json").read_text(encoding="utf-8"))
    assert any("reunião" in i["texto"] for i in (itens["itens"] if isinstance(itens, dict) else itens))
    assert "Não entendi" in ponte._executar_cfg_plano({"acao": "evento_criar", "texto": "   "})
    ponte.shutdown()


def test_agente_le_a_area_de_transferencia(tmp_path):
    import json
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    (Path(app.paths.memory) / "clipboard.json").write_text(
        json.dumps([{"id": "1", "texto": "link importante", "quando": 1}]), encoding="utf-8")
    assert construir_registro_completo(ponte, executor=ponte._executar_cfg_plano).obter("clipboard_ler")["nivel"] == "livre"
    assert "link importante" in ponte._executar_cfg_plano({"acao": "clipboard_ler"})
    ponte.shutdown()


def test_agente_encerra_tarefa_com_protecao(tmp_path, monkeypatch):
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    assert construir_registro_completo(ponte, executor=ponte._executar_cfg_plano).obter("tarefa_encerrar")["nivel"] == "sempre"
    assert "protegido" in ponte._executar_cfg_plano({"acao": "tarefa_encerrar", "nome": "explorer.exe"}).lower()
    assert "encontrei" in ponte._executar_cfg_plano({"acao": "tarefa_encerrar", "nome": "programa-que-nao-existe-x"}).lower()
    ponte.shutdown()


def test_hub_recebe_a_lista_de_ferramentas_e_o_estado_tem_os_niveis(tmp_path):
    import json
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ferramentas = {f["nome"]: f for f in json.loads(ponte.agente_ferramentas())}
    assert ferramentas["musica_controlar"]["nivel"] == "livre"
    assert ferramentas["fechar_app"]["nivel"] == "sempre"
    assert "descricao" in ferramentas["abrir_aba"]
    estado = json.loads(ponte.obter_estado())
    assert "agente_niveis" in estado
    ponte.shutdown()


def test_hub_tem_grupo_nucleo_com_nivel_por_ferramenta():
    hub = (ROOT / "pestinha" / "ui" / "web" / "hub.js").read_text(encoding="utf-8")
    assert "'nucleo'" in hub and "agente_niveis" in hub and "agente_ferramentas" in hub


def test_agente_le_e_adiciona_na_prateleira(tmp_path):
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    reg = construir_registro_completo(ponte, executor=ponte._executar_cfg_plano)
    assert reg.obter("prateleira_adicionar")["nivel"] == "pergunta_uma_vez"
    assert "vazia" in ponte._executar_cfg_plano({"acao": "prateleira_ler"}).lower()
    arquivo = tmp_path / "foto.png"
    arquivo.write_text("x", encoding="utf-8")
    assert "Guardei" in ponte._executar_cfg_plano({"acao": "prateleira_adicionar", "caminho": str(arquivo)})
    assert "foto.png" in ponte._executar_cfg_plano({"acao": "prateleira_ler"})
    assert "não existe" in ponte._executar_cfg_plano({"acao": "prateleira_adicionar", "caminho": str(tmp_path / "nada.png")}).lower()
    ponte.shutdown()


def test_agente_le_notificacoes_e_define_wallpaper(tmp_path, monkeypatch):
    import json
    from pestinha.automacao.ferramentas_agente import construir_registro_completo
    from pestinha.compacta import wallpapers
    monkeypatch.setattr(wallpapers, "aplicar_imagem", lambda caminho: True)  # nunca toca no papel de parede real
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    reg = construir_registro_completo(ponte, executor=ponte._executar_cfg_plano)
    assert reg.obter("notificacoes_ler")["nivel"] == "livre"
    assert reg.obter("wallpaper_definir")["nivel"] == "pergunta_uma_vez"
    assert isinstance(ponte._executar_cfg_plano({"acao": "notificacoes_ler"}), str)
    imagem = tmp_path / "fundo.jpg"
    imagem.write_text("x", encoding="utf-8")
    resposta = ponte._executar_cfg_plano({"acao": "wallpaper_definir", "caminho": str(imagem)})
    assert resposta == "Papel de parede trocado."
    assert "imagem" in ponte._executar_cfg_plano({"acao": "wallpaper_definir", "caminho": str(tmp_path / "doc.txt")}).lower() or \
        "não existe" in ponte._executar_cfg_plano({"acao": "wallpaper_definir", "caminho": str(tmp_path / "nada.png")}).lower()
    ponte.shutdown()


def test_historico_do_nucleo_lista_feito_e_pedidos(tmp_path):
    import json
    app, ponte, _avisos = _ponte_com_fluxo(tmp_path)
    ponte._registrar_auditoria({"acao": "musica", "comando": "proxima"}, "Pulei para a próxima música.")
    ponte._pedidos_nao_atendidos.append("envia o relatório")
    historico = json.loads(ponte.agente_historico())
    assert historico["feito"][-1]["resultado"] == "Pulei para a próxima música."
    assert historico["feito"][-1]["quando"]
    assert historico["pedidos"] == [{"indice": 0, "pedido": "envia o relatório"}]
    ponte.agente_descartar_pedido(0)
    assert json.loads(ponte.agente_historico())["pedidos"] == []
    ponte.shutdown()


def test_hub_tem_grupo_historico_do_nucleo():
    hub = (ROOT / "pestinha" / "ui" / "web" / "hub.js").read_text(encoding="utf-8")
    assert "'historico'" in hub and "agente_historico" in hub and "agente_descartar_pedido" in hub
