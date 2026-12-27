# 'abre X e digita Y': corrida entre o abrir e o digitar

- A marca "app abrindo" era feita DEPOIS de pc.abrir retornar, mas a busca leva segundos: o 'e digita' disparava junto e digitava na janela que tinha foco (o texto ia para o Chrome). Agora a marca e a lista de janelas são feitas no despacho, antes da thread rodar.
- janela_nova pula janelas do próprio processo: o balão "Abrindo…" do Núcleo aparecia antes do app e era levado ao foco no lugar dele.
- Se o app abrir como aba numa janela já existente (sem hwnd novo), aceita a troca de primeiro plano; se nada vier, avisa em vez de digitar às cegas.
- Pequena pausa depois de trazer a janela: o foco demora ~0,5 s a assentar antes das teclas.
