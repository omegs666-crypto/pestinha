"""Ferramentas do agente: cada uma tem nome, descrição e nível de permissão. O laço só roda o que a permissão libera."""

import threading

NIVEIS = ("livre", "pergunta_uma_vez", "sempre")
PARADA = threading.Event()


def parar_agente():
    """Esc duas vezes (ou pânico): interrompe o plano antes do próximo passo."""
    PARADA.set()


def liberar_agente():
    PARADA.clear()


class Registro:
    def __init__(self):
        self._ferramentas = {}

    def adicionar(self, nome, descricao, nivel, executar, args=()):
        if nivel not in NIVEIS:
            raise ValueError(f"nível desconhecido: {nivel}")
        self._ferramentas[nome] = {"descricao": descricao, "nivel": nivel, "executar": executar, "args": tuple(args)}

    def obter(self, nome):
        return self._ferramentas.get(nome)

    def nomes(self):
        return sorted(self._ferramentas)


def executar_plano(registro, passos, pedir_permissao, limite=8):
    """Executa os passos em ordem. Para em `limite` passos. Ferramenta sem permissão é pulada e registrada."""
    resultados = []
    aprovadas = set()
    for passo in passos[:limite]:
        nome = passo.get("ferramenta")
        if PARADA.is_set():
            resultados.append({"ferramenta": nome, "ok": False, "motivo": "parado"})
            continue
        ferramenta = registro.obter(nome)
        if ferramenta is None:
            resultados.append({"ferramenta": nome, "ok": False, "motivo": "ferramenta desconhecida"})
            continue
        nivel = ferramenta["nivel"]
        liberada = nivel == "livre" or (nivel == "pergunta_uma_vez" and nome in aprovadas)
        if not liberada:
            if not pedir_permissao(nome, nivel):
                resultados.append({"ferramenta": nome, "ok": False, "motivo": "sem permissão"})
                continue
            if nivel == "pergunta_uma_vez":
                aprovadas.add(nome)
        resultado = ferramenta["executar"](**(passo.get("args") or {}))
        resultados.append({"ferramenta": nome, "ok": True, "resultado": resultado})
    return resultados


def construir_registro(ponte):
    """Ferramentas de consulta ligadas às funções reais do app (todas livres: só leem)."""
    from .funcoes import FUNCOES
    reg = Registro()
    reg.adicionar("listar_funcoes", "Lista as funções do app com a descrição de cada uma.", "livre",
                  lambda: sorted(FUNCOES))
    reg.adicionar("ver_auditoria", "Mostra as ações já executadas pelo Núcleo.", "livre",
                  lambda: list(ponte._auditoria))
    reg.adicionar("pedidos_anotados", "Mostra os pedidos que o Núcleo ainda não sabe fazer.", "livre",
                  lambda: list(ponte._pedidos_nao_atendidos))
    reg.adicionar("musica_atual", "Mostra a música que está tocando no Spotify.", "livre",
                  lambda: {"titulo": (getattr(ponte, "_midia_dados", None) or {}).get("titulo")})
    return reg


MAPA_ACOES = {
    "musica_controlar": ("musica", "Controla a música: tocar ou pausar, próxima ou anterior.", "livre",
                         lambda args: {"acao": "musica", "comando": args.get("comando", "tocar_pausar")}),
    "abrir_app": ("abrir_app", "Abre um aplicativo.", "pergunta_uma_vez",
                  lambda args: {"acao": "abrir_app", "app": str(args.get("app", ""))[:60]}),
    "fechar_app": ("fechar_app", "Fecha um aplicativo.", "sempre",
                   lambda args: {"acao": "fechar_app", "app": str(args.get("app", ""))[:60]}),
    "capturar_tela": ("capturar_tela", "Tira um print da tela.", "pergunta_uma_vez",
                      lambda args: {"acao": "capturar_tela"}),
    "abrir_aba": ("abrir_aba", "Abre uma aba da ilha compacta: busca, ia, calendario, notas, prateleira, wallpapers, clipboard, controles, tempo, tarefas, notificacoes, musica, ferramentas ou tradutor.", "livre",
                   lambda args: {"acao": "abrir_aba", "aba": str(args.get("aba", ""))}),
    "notas_ler": ("notas_ler", "Lê as notas do usuário.", "livre",
                  lambda args: {"acao": "notas_ler"}),
    "notas_anotar": ("notas_anotar", "Anota um texto nas notas do usuário.", "pergunta_uma_vez",
                     lambda args: {"acao": "notas_anotar", "texto": str(args.get("texto", ""))}),
    "evento_criar": ("evento_criar", "Marca um evento ou lembrete no calendário, com data e hora no texto.", "pergunta_uma_vez",
                     lambda args: {"acao": "evento_criar", "texto": str(args.get("texto", ""))}),
    "tela_clicar": ("tela_clicar", "Clica num botão, aba ou item da janela ativa pelo nome.", "sempre",
                     lambda args: {"acao": "tela_clicar", "nome": str(args.get("nome", ""))[:80]}),
    "tela_digitar": ("tela_digitar", "Digita um texto num campo da janela ativa pelo nome do campo.", "sempre",
                     lambda args: {"acao": "tela_digitar", "campo": str(args.get("campo", ""))[:80],
                                   "texto": str(args.get("texto", ""))[:300]}),
    "tela_ver": ("tela_ver", "Olha a tela inteira com o modelo com visão (qwen3-vl) e descreve o que aparece.", "livre",
                  lambda args: {"acao": "tela_ver"}),
    "tela_teclas": ("tela_teclas", "Pressiona teclas na janela ativa: enter, esc, tab, setas, pageup/pagedown, home/end, f1-f12, ctrl+c, ctrl+v, ctrl+z, alt+tab. Combos perigosos (alt+f4, win+l, shift+delete) são recusados.", "pergunta_uma_vez",
                     lambda args: {"acao": "tela_teclas", "sequencia": str(args.get("sequencia") or args.get("tecla") or "")[:40]}),
    "tela_rolar": ("tela_rolar", "Rola a janela ativa para cima ou para baixo.", "livre",
                   lambda args: {"acao": "tela_rolar", "direcao": str(args.get("direcao", "baixo"))[:10]}),
    "tela_apontar": ("tela_apontar", "Clica com o mouse real no centro de um elemento pelo nome — para o que o clique programado não alcança (links, ícones, desenhos).", "sempre",
                     lambda args: {"acao": "tela_apontar", "nome": str(args.get("nome", ""))[:80]}),
    "telegram_enviar": ("telegram_enviar", "Envia uma mensagem para um chat do seu Telegram (canal ligado no Hub).", "sempre",
                        lambda args: {"acao": "telegram_enviar",
                                      "texto": str(args.get("texto", args.get("mensagem", "")))[:3500],
                                      "chat": str(args.get("chat", args.get("chat_id", "")))[:40]}),
    "piloto": ("piloto", "Modo Piloto: dirige a tela sozinho até concluir o objetivo (clica, digita, rola janelas). Precisa estar ligado no Hub.", "sempre",
               lambda args: {"acao": "piloto",
                             "objetivo": str(args.get("objetivo", args.get("tarefa", "")))[:300]}),
    "tela_ler": ("tela_ler", "Descreve o que está na janela ativa (botões, campos, textos), sem clicar.", "livre",
                  lambda args: {"acao": "tela_ler"}),
    "prateleira_ler": ("prateleira_ler", "Mostra o que está guardado na Prateleira.", "livre",
                        lambda args: {"acao": "prateleira_ler"}),
    "prateleira_adicionar": ("prateleira_adicionar", "Guarda um arquivo ou pasta na Prateleira.", "pergunta_uma_vez",
                              lambda args: {"acao": "prateleira_adicionar", "caminho": str(args.get("caminho", ""))[:400]}),
    "notificacoes_ler": ("notificacoes_ler", "Lê as notificações recebidas do Windows.", "livre",
                         lambda args: {"acao": "notificacoes_ler"}),
    "wallpaper_definir": ("wallpaper_definir", "Troca o papel de parede por uma imagem do PC.", "pergunta_uma_vez",
                          lambda args: {"acao": "wallpaper_definir", "caminho": str(args.get("caminho", ""))[:400]}),
    "clipboard_ler": ("clipboard_ler", "Mostra os últimos itens copiados.", "livre",
                       lambda args: {"acao": "clipboard_ler"}),
    "tarefa_encerrar": ("tarefa_encerrar", "Encerra um programa ou processo pelo nome.", "sempre",
                        lambda args: {"acao": "tarefa_encerrar", "nome": str(args.get("nome", ""))[:80]}),
    "clima": ("clima", "Mostra o tempo agora numa cidade (internet, Open-Meteo).", "livre",
              lambda args: {"acao": "clima", "cidade": str(args.get("cidade", ""))[:80]}),
    "traduzir": ("traduzir", "Traduz um texto para outro idioma (pt, en, es, fr, de, it, ja, ko, zh).", "livre",
                 lambda args: {"acao": "traduzir", "texto": str(args.get("texto", ""))[:4000],
                               "para": str(args.get("para", "en"))[:4]}),
    "cotacao": ("cotacao", "Mostra quanto vale uma moeda em reais (USD, EUR, BTC...).", "livre",
                lambda args: {"acao": "cotacao", "moeda": str(args.get("moeda", "USD"))[:6]}),
    "noticias": ("noticias", "Lê as manchetes do G1.", "livre",
                 lambda args: {"acao": "noticias"}),
    "web_pesquisar": ("web_pesquisar", "Pesquisa um termo na internet (resposta instantânea).", "livre",
                      lambda args: {"acao": "web_pesquisar", "termo": str(args.get("termo", ""))[:200]}),
    "http_pedir": ("http_pedir", "Chama um endereço de API http(s) que você indicar.", "sempre",
                   lambda args: {"acao": "http_pedir", "url": str(args.get("url", ""))[:400],
                                 "metodo": str(args.get("metodo", "GET"))[:6]}),
    "hora_agora": ("hora", "Diz que horas e que dia são agora.", "livre",
                   lambda args: {"acao": "hora"}),
    "resumo_dia": ("resumo_dia", "Resumo do dia: hora, lembretes de hoje, tempo de tela, clima e manchetes.", "livre",
                   lambda args: {"acao": "resumo_dia", "cidade": str(args.get("cidade", ""))[:80]}),
    "pc_status": ("status_pc", "Mostra uso de CPU, memória, disco e bateria do PC.", "livre",
                  lambda args: {"acao": "status_pc"}),
    "volume_ajustar": ("volume", "Mexe no volume do PC: subir, descer, definir nível (0-100), mudo ou desmudo.", "livre",
                       lambda args: {"acao": "volume", "comando": str(args.get("comando", "ver"))[:10],
                                     "nivel": args.get("nivel")}),
    "brilho_ajustar": ("brilho", "Mexe no brilho da tela (só notebooks): subir, descer ou definir nível (0-100).", "livre",
                       lambda args: {"acao": "brilho", "comando": str(args.get("comando", "ver"))[:10],
                                     "nivel": args.get("nivel")}),
    "pc_bloquear": ("bloquear", "Bloqueia a tela do PC na hora.", "pergunta_uma_vez",
                    lambda args: {"acao": "bloquear"}),
    "pc_energia": ("energia", "Desliga ou reinicia o PC com 30 segundos de margem; 'cancelar' aborta.", "sempre",
                   lambda args: {"acao": "energia", "comando": str(args.get("comando", "desligar"))[:10]}),
    "hub_alternar": ("hub_alternar", "Liga ou desliga uma função do Hub.", "pergunta_uma_vez",
                     lambda args: {"acao": "hub_alternar", "funcao": args.get("funcao"),
                                   "valor": "true" if args.get("valor") in (True, "true") else "false"}),
}


def _argumentos(montar):
    """Nomes que a ferramenta lê de `args`: sem eles o modelo chuta ("nome" no lugar de "app")."""
    lidos = []

    class Espia(dict):
        def get(self, chave, padrao=None):
            if chave not in lidos:
                lidos.append(chave)
            return padrao

    montar(Espia())
    return lidos


def linha_ferramenta(nome, ferramenta):
    args = ", ".join(ferramenta.get("args") or ())
    return f"- {nome}{f' (args: {args})' if args else ''}: {ferramenta['descricao']}"


def construir_registro_completo(ponte, executor, niveis=None):
    """Consultas (livres) e ações reais; cada ação é montada e passa pelo mesmo executor do Núcleo."""
    reg = construir_registro(ponte)
    for nome, (_acao, descricao, nivel, montar) in MAPA_ACOES.items():
        nivel = (niveis or {}).get(nome, nivel)
        reg.adicionar(nome, descricao, nivel, lambda _m=montar, **args: executor(_m(args)), _argumentos(montar))
    return reg


def plano_do_modelo(texto):
    """JSON {"passos": [...]} do modelo → lista de passos; formato ruim vira lista vazia.

    Modelos de nuvem costumam embrulhar o JSON em cercas ```json ou num texto à volta:
    tiro a cerca e fico com o primeiro { até o último }.
    """
    import json
    import re
    bruto = str(texto).strip()
    if "```" in bruto:
        bruto = re.sub(r"```[a-zA-Z]*", "", bruto).strip()
    if not bruto.startswith("{"):
        ini, fim = bruto.find("{"), bruto.rfind("}")
        bruto = bruto[ini:fim + 1] if 0 <= ini < fim else bruto
    try:
        dados = json.loads(bruto)
    except (ValueError, TypeError):
        return []
    passos = dados.get("passos") if isinstance(dados, dict) else None
    if not isinstance(passos, list):
        return []
    saida = []
    for passo in passos[:8]:
        if isinstance(passo, dict) and isinstance(passo.get("ferramenta"), str):
            args = passo.get("args") if isinstance(passo.get("args"), dict) else {}
            saida.append({"ferramenta": passo["ferramenta"], "args": args})
    return saida


def executar_plano_com_pausa(registro, passos, aprovar=False):
    """Roda os passos até o primeiro que pede permissão; devolve (resultados, passos que faltam).

    Com aprovar=True, o passo que estava parado é liberado e o plano segue até o fim ou até o próximo pedido.
    """
    resultados, faltam = [], list(passos)
    liberado = False
    while faltam:
        passo = faltam[0]
        ferramenta = registro.obter(passo.get("ferramenta"))
        precisa = ferramenta is not None and ferramenta["nivel"] != "livre" and not (aprovar and not liberado)
        if precisa:
            return resultados, faltam
        if aprovar:
            liberado = True
        parcial = executar_plano(registro, [passo], pedir_permissao=lambda n, v: True)
        resultados.extend(parcial)
        faltam = faltam[1:]
    return resultados, faltam


def prompt_plano(pedido, registro):
    """Mensagens para o modelo local montar um plano só com as ferramentas do registro."""
    linhas = [f'{linha_ferramenta(nome, registro.obter(nome))} (permissão: {registro.obter(nome)["nivel"]})'
              for nome in registro.nomes()]
    sistema = ("Você planeja tarefas do app Pestinha. Responda somente JSON no formato "
               '{"passos": [{"ferramenta": "nome", "args": {}}]}. Use apenas as ferramentas abaixo. '
               'Se nenhuma servir, responda {"passos": []}.\nFerramentas:\n' + "\n".join(linhas))
    return [{"role": "system", "content": sistema}, {"role": "user", "content": pedido}]


def validar_cfg(cfg):
    """Confere a ação montada pelo modelo contra o catálogo: ação, opções e campos obrigatórios. None = válida."""
    from .catalogo import ACOES
    spec = ACOES.get(cfg.get("acao"))
    if spec is None:
        return "Essa ação não existe."
    for campo in spec["campos"]:
        valor = cfg.get(campo["chave"], campo.get("padrao"))
        ids = [o["id"] if isinstance(o, dict) else o for o in campo.get("opcoes", [])]
        if campo["tipo"] == "opcao" and valor not in ids:
            return f"Opção inválida para {campo['rotulo'].lower()}."
        if campo["tipo"] == "app" and not str(valor or "").strip():
            return "Diga qual aplicativo."
    return None


def ferramenta_direta(comando):
    """Frases comuns que já sabem a ferramenta, sem perguntar ao modelo. None quando não reconhece."""
    from ..sense.comando_voz import normalizado
    texto = normalizado(comando)
    palavras = texto.split()
    conjunto = set(palavras)
    if palavras and palavras[0] in {"clica", "clicar", "clique", "clicue"}:
        nome = [w for w in palavras[1:] if w not in {"em", "no", "na", "o", "a", "botao", "de", "do", "da"}]
        return [{"ferramenta": "tela_clicar", "args": {"nome": " ".join(nome)}}] if nome else None
    if conjunto & {"tela", "janela", "vejo", "vendo", "escrito"} and conjunto & {
            "veja", "olha", "olhe", "ve", "ver", "mostra", "mostre", "le", "leia", "descreve", "descreva", "tem", "esta",
            "aberto", "abertos", "vendo", "vejo"} or "o que voce ve" in texto or "o que vc ve" in texto:
        estrutura = conjunto & {"botoes", "botao", "elementos", "campos", "estrutura", "controles", "itens"}
        return [{"ferramenta": "tela_ler" if estrutura else "tela_ver", "args": {}}]
    if "notificacoes" in conjunto or "notificacao" in conjunto:
        return [{"ferramenta": "notificacoes_ler", "args": {}}]
    if "notas" in conjunto and conjunto & {"le", "mostra", "mostre", "quais", "minhas", "ver", "veja", "tem"}:
        return [{"ferramenta": "notas_ler", "args": {}}]
    if conjunto & {"copiei", "copiado", "copiada", "clipboard", "transferencia"}:
        return [{"ferramenta": "clipboard_ler", "args": {}}]
    if "prateleira" in conjunto and not conjunto & {"guarda", "coloca", "adiciona", "bota", "poe"}:
        return [{"ferramenta": "prateleira_ler", "args": {}}]
    if conjunto & {"clima", "previsao", "temperatura", "chuva", "chover", "graus"}:
        for sep in (" em ", " no ", " na ", " de ", " para ", " pra "):
            if sep in texto:
                return [{"ferramenta": "clima", "args": {"cidade": texto.rsplit(sep, 1)[-1].strip()}}]
        return [{"ferramenta": "clima", "args": {"cidade": ""}}]
    if conjunto & {"cotacao", "cambio", "dolar", "dolares", "euro", "euros", "bitcoin"}:
        moeda = "EUR" if conjunto & {"euro", "euros"} else "BTC" if "bitcoin" in conjunto else "USD"
        return [{"ferramenta": "cotacao", "args": {"moeda": moeda}}]
    if conjunto & {"noticias", "noticia", "manchetes", "jornal"}:
        return [{"ferramenta": "noticias", "args": {}}]
    if conjunto & {"pesquisa", "pesquise", "procura", "procure", "busque"} and \
            conjunto & {"internet", "web", "online", "google", "net"}:
        paradas = {"pesquisa", "pesquise", "procura", "procure", "busca", "busque", "na", "no",
                   "internet", "web", "online", "google", "net", "por", "sobre", "o", "a",
                   "para", "pra", "me"}
        termo = " ".join(w for w in palavras if w not in paradas)
        return [{"ferramenta": "web_pesquisar", "args": {"termo": termo}}] if termo else None
    return None
