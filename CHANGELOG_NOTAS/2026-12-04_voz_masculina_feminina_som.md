# Voz masculina/feminina no menu e movimento do Jorge guiado pelo som

Voz do Jorge
- A seleção masculina/feminina estava no painel lateral (ficha), que foi escondido na reorganização do chat. Voltou ao menu ⋮ como "Voz do Jorge", com o mesmo `id` (`ficha-tts`) e o mesmo fluxo de gravação.
- O aviso de download da voz fixa (Kokoro, ~330 MB) também voltou ao menu.

Caminho da fala (já existente, sem mudança)
1. Voz fixa local (Kokoro, via sherpa-onnx), masculina ou feminina. Roda offline.
2. Se não houver Kokoro: síntese do próprio modelo de chat (`/v1/audio/speech` do Ollama), quando o modelo tem a capacidade "speech".
3. Se nada disso estiver disponível: voz do Windows (System.Speech).

Movimento com som
- `pestinha/sense/ouvir.py`: `_blocos` informa o volume (RMS) de cada bloco de 0,1 s; `Ouvinte.nivel` emite esse valor. Continua sem gravar nada em disco.
- `pestinha/ui/web_bridge.py`: sinal `voz_nivel` leva o volume para a página.
- `ilha.js`: a onda do campo de texto segue o volume do microfone. O Jorge só mexe enquanto a voz dele toca (envelope da síntese) ou enquanto o microfone capta (`falandoAgora`).

Limites
- Ao acordado no chat, o Jorge mantém os olhos abertos; a animação dos braços ainda depende do estado "acordado", não só do som. Deixar a animação dos braços totalmente guiada pelo som exige mexer no desenho dos braços, e fica como próximo passo.
- Não houve validação visual; os testes cobrem o volume enviado e o comportamento estrutural.
