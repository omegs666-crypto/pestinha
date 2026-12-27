# "digita" por voz: texto livre no cursor

- "Ok Núcleo, digita reunião amanhã" digita o texto onde o cursor estiver — sem IA, sem pré-salvar, em menos de 1 s.
- "abre o bloco de notas e digita oi" abre o app, espera/traz a janela nova pra frente (AttachThreadInput: SetForegroundWindow nu é negado) e só então digita — se a janela não vier, avisa em vez de jogar o texto na janela errada.
- Digitação por SendInput UTF-16 (acentos e emoji). Cuidado: keybd_event perde caracteres (õ, —) e o INPUT precisa de 40 bytes no x64, senão falha calado.
- Conector "pra mim" depois do verbo é removido ("digita pra mim: texto").
