"""Impulsos forçados: você manda um sinal para um canal sensorial do cérebro do pet.

O impulso entra no mesmo caminho dos sinais reais (a rede recebe a intensidade do canal) e vale só
por um tempo curto. Assim o pet reage pelo próprio cérebro, e não por um atalho paralelo.
"""

IMPULSO_S = 1.5          # quanto tempo o impulso fica ativo
INTENSIDADE = 1.0        # força do impulso (0 a 1)


def aplicar(intensidades, forcados, agora):
    """Soma os impulsos ainda válidos às intensidades dos canais.

    Devolve (intensidades, forcados_validos): impulsos vencidos saem da lista e nunca voltam.
    """
    validos = {canal: (valor, ate) for canal, (valor, ate) in forcados.items() if agora <= ate}
    for canal, (valor, _ate) in validos.items():
        intensidades[canal] = max(intensidades.get(canal, 0.0), valor)
    return intensidades, validos
