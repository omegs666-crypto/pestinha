"""O Jorge lê arquivos de texto das pastas conhecidas quando você pede pelo nome."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pestinha.sense.arquivos_jorge import buscar_arquivo, ler_texto  # noqa: E402
from pestinha.sense.comando_voz import nome_arquivo_pedido  # noqa: E402


def test_pedido_de_leitura_extrai_o_nome_do_arquivo():
    assert nome_arquivo_pedido("lê o arquivo relatorio de vendas") == "relatorio de vendas"
    assert nome_arquivo_pedido("abre o arquivo notas.txt") == "notas txt"
    assert nome_arquivo_pedido("pausa a música") is None


def test_busca_acha_o_arquivo_dentro_das_pastas_permitidas(tmp_path):
    pasta = tmp_path / "Downloads"
    (pasta / "sub").mkdir(parents=True)
    (pasta / "sub" / "relatorio de vendas.txt").write_text("vendas: 10", encoding="utf-8")
    (pasta / "foto.png").write_bytes(b"\x89PNG")
    achado = buscar_arquivo("relatorio de vendas", [pasta, tmp_path / "inexistente"])
    assert achado == pasta / "sub" / "relatorio de vendas.txt"
    assert buscar_arquivo("foto", [pasta]) is None          # imagem não é lida como texto
    assert buscar_arquivo("nada assim", [pasta]) is None


def test_leitura_limita_o_tamanho_e_so_aceita_texto(tmp_path):
    arquivo = tmp_path / "grande.md"
    arquivo.write_text("a" * 50_000, encoding="utf-8")
    assert len(ler_texto(arquivo)) == 40_000
    binario = tmp_path / "dados.exe"
    binario.write_bytes(b"MZ")
    assert ler_texto(binario) is None
