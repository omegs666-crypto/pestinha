"""Estado e geometria da vista da rede (sem desenho): expandir, mover nós e zoom.

Tudo fica em coordenadas de "mundo". A vista converte mundo -> tela com um único
zoom e um único deslocamento. Caixas e conexões passam pela mesma conversão, então
ao dar zoom elas crescem juntas e as linhas continuam ligadas aos mesmos pontos.
"""

ZOOM_MIN, ZOOM_MAX = 0.5, 3.0
PASSO_ZOOM = 1.1
TAMANHO_EXPANDIDO = (1500, 900)


class Vista:
    def __init__(self):
        self.zoom = 1.0
        self.deslocamento = (0.0, 0.0)     # em pixels de tela
        self.expandida = False
        self._normal = None                  # tamanho guardado ao expandir
        self.nos = {}                        # id -> (x, y) em mundo
        self.tamanhos = {}                   # id -> (largura, altura) em mundo
        self.ligacoes = []                   # (origem, destino)

    # ----- expandir -----
    def alternar_expansao(self, tamanho_atual, area_tela):
        """Devolve o tamanho que a janela deve ter. Expandido fica dentro da área disponível."""
        if self.expandida:
            self.expandida = False
            return self._normal
        self._normal = tamanho_atual
        self.expandida = True
        w = min(TAMANHO_EXPANDIDO[0], area_tela[0] - 40)
        h = min(TAMANHO_EXPANDIDO[1], area_tela[1] - 40)
        return (w, h)

    # ----- zoom -----
    def ampliar(self, ponto_tela, para_cima):
        """Zoom centrado no ponto do cursor: o que está sob o cursor fica parado."""
        novo = self.zoom * (PASSO_ZOOM if para_cima else 1 / PASSO_ZOOM)
        novo = min(ZOOM_MAX, max(ZOOM_MIN, novo))
        fator = novo / self.zoom
        px, py = ponto_tela
        dx, dy = self.deslocamento
        self.deslocamento = (px - (px - dx) * fator, py - (py - dy) * fator)
        self.zoom = novo

    # ----- conversão -----
    def para_tela(self, x, y):
        dx, dy = self.deslocamento
        return (dx + x * self.zoom, dy + y * self.zoom)

    def para_mundo(self, x, y):
        dx, dy = self.deslocamento
        return ((x - dx) / self.zoom, (y - dy) / self.zoom)

    def caixa_tela(self, id_no):
        """Retângulo (x, y, w, h) do nó na tela: tamanho e posição escalados pelo mesmo zoom."""
        x, y = self.nos[id_no]
        w, h = self.tamanhos[id_no]
        sx, sy = self.para_tela(x, y)
        return (sx, sy, w * self.zoom, h * self.zoom)

    # ----- mover -----
    def mover(self, id_no, dx_tela, dy_tela):
        """Arrasta um nó (movimento em tela convertido para mundo). Livre: sem limite de grade."""
        x, y = self.nos[id_no]
        self.nos[id_no] = (x + dx_tela / self.zoom, y + dy_tela / self.zoom)

    def ancoras(self, id_no):
        """Pontos de conexão do nó em mundo: entrada à esquerda, saída à direita, no meio da altura."""
        x, y = self.nos[id_no]
        w, h = self.tamanhos[id_no]
        return (x, y + h / 2), (x + w, y + h / 2)

    def conexao(self, origem, destino):
        """Curva da conexão em tela, calculada a partir dos nós atuais: segue o nó quando ele é movido."""
        _, (ox, oy) = self.ancoras(origem)
        (dx_, dy_), _ = self.ancoras(destino)
        p0 = self.para_tela(ox, oy)
        p3 = self.para_tela(dx_, dy_)
        c = max(40.0, abs(p3[0] - p0[0]) * 0.5)
        return (p0, (p0[0] + c, p0[1]), (p3[0] - c, p3[1]), p3)
