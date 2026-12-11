# Privacidade do Pestinha

O processamento normal do Pestinha roda no seu computador e não envia telemetria, dados de atividade
ou conversas a serviços externos. Modelos opcionais são baixados do Hugging Face ou do GitHub quando você pede.

O chat padrão conecta somente ao Ollama local em `127.0.0.1:11434`; a voz é processada localmente.
Se você configurar uma URL de TTS, confira o destino: uma URL remota receberá o texto enviado para fala.

## O que ele lê

- O **nome** do programa em primeiro plano (por exemplo `code.exe`). Nunca o título nem o conteúdo da janela.
- Quanto tempo você está sem usar teclado ou mouse, e se o teclado ou o mouse foram usados agora.
- A posição do cursor, para saber se ele encostou na bolinha, se você está em cima do pet (carinho,
  cutucar) ou perto dele no cantinho do castigo.
- Se uma janela cobre a tela inteira (para não aparecer em jogos ou apresentações).
- A posição e o tamanho das janelas abertas, para ele poder pousar nas barras de título.
- O áudio que sai do computador (loopback), **somente depois que você clica em "Iniciar áudio"** na aba
  Música da ilha. Ele só calcula níveis e espectro para o visualizador: nada é gravado, guardado ou enviado.
- O microfone **somente enquanto você clica em "Falar"** na aba Chat local.
  Na ilha web, a transcrição usa o Parakeet local; no fallback nativo do Windows,
  usa `System.Speech`. O áudio não é gravado em arquivo.

Ele **não** lê o conteúdo nem o título de nenhuma janela, página, documento ou conversa.

## Chat local e voz

- Modelos são listados em `http://127.0.0.1:11434/v1/models`; prompts e respostas
  usam o serviço Ollama local em `127.0.0.1`. A integração ignora proxies do
  ambiente e recusa redirecionamentos para outros endereços.
- Se a variável `OLLAMA_API_KEY` existir, seu valor é enviado apenas ao servidor
  de loopback. A chave não é gravada nas permissões nem nos logs.
- A conversa e o texto transcrito ficam **somente na memória durante a sessão**.
  O botão **Analisar resultados** compartilha métricas resumidas e alguns logs
  recentes com o modelo local somente depois do seu clique.
- As respostas podem ser lidas em voz alta localmente quando você ativa
  **Ler respostas**. No Windows, a síntese usa `System.Speech`; no macOS/Linux,
  usa o sintetizador local disponível (`say`/`spd-say`). Entrada por microfone
  está disponível nesta implementação no Windows.

### Sua voz

- O botão **Falar** do chat usa o microfone só enquanto você fala (para sozinho após 1,2 s de silêncio
  ou 12 s). O áudio fica na memória e **nunca é gravado em disco**.
- Na ilha web, a transcrição é feita no PC pelo Parakeet (NVIDIA) via sherpa-onnx. O modelo (~670 MB) só é baixado
  quando você clica em **Baixar** na ilha, vem do Hugging Face numa revisão fixa, é conferido por SHA-256
  e fica em `%LOCALAPPDATA%\Pestinha\Models`. Depois disso funciona offline.
- A resposta falada usa a voz do modelo do Ollama local (`/v1/audio/speech`, por exemplo lfm3-omni); se
  nenhum modelo instalado tiver voz, usa a voz do Windows.

## O que ele grava

Tudo fica na pasta de dados, mostrada na tela de configurações. Ela é `memory/` ao lado do programa ou, no
executável do Windows, `%LOCALAPPDATA%\Pestinha` (a menos que já exista uma `memory/` ao lado dele). Abaixo,
`memory/` significa essa pasta. Desinstalar o programa não apaga esses dados.

Do app e seu, direto em `memory/`:

| Arquivo | Conteúdo |
|---|---|
| `permissions.json` | As opções que você escolheu |
| `timeline.csv` | Uma linha por minuto: hora, categoria de programa, trocas de janela, ocioso. Só com "Registrar minha rotina" ligado, que vem desligado. O pet ainda não usa esse histórico |
| `panels.json` | Posição dos painéis, do notebook e da placa |
| `web_layout.json` | Disposição dos widgets do aba Layout da ilha (só ids, tipos e posições) |
| `web_diagrama.json` | Fluxos de interação desenhados na aba Diagramas da ilha (diagrama livre) |
| `logs/pestinha.log` | Mensagens do programa e erros inesperados (sem conteúdo de janelas) |

De cada personagem, em `memory/pets/<pet>/` (um personagem não lê a memória do outro):

| Arquivo | Conteúdo |
|---|---|
| `nervous.json` | Estado da rede neural (habituação e aprendizado) |
| `episodes.jsonl`, `preferences.json` | Resultado de cada travessura e preferências aprendidas |
| `conditioning.json` | O que ele aprendeu a antecipar |
| `drives.json` | Energia, estimulação e carência |
| `protest.json`, `sad_protest.json` | Insatisfação e tristeza |
| `castigo.json` | Fugas do cantinho, rancor e receio |
| `convivencia.json` | Contagens do que você faz com ele (cutucadas, carinhos, dispensas, arremessos) e quais falas você respondeu. Não guarda texto seu nem conteúdo de janelas |
| `reacoes.json` | Reações que você configura na aba Diagramas (gatilho, falas e ações) e se as falas com IA local estão ligadas |
| `.migrado` | Só existe se a memória veio da versão antiga: quando migrou e o hash de cada arquivo |

Quem usou uma versão antiga (arquivos soltos em `memory/`) tem a memória migrada sozinha na primeira
abertura. Os originais não são apagados: ficam em `memory/legado/<pet>/`. Se a migração não puder ser
concluída (por exemplo, um arquivo já existe com outro conteúdo), nada é sobrescrito, ele continua usando
os arquivos antigos e avisa no ícone da bandeja.

## Como apagar

- Na tela de configurações, **Apagar histórico** apaga a rotina (`timeline.csv`), inclusive o minuto que
  ainda estava na memória.
- **Apagar todos os dados do Pestinha** apaga a pasta `memory/` inteira, com a memória de todos os personagens (pede confirmação, desliga o início com o Windows e fecha o programa). Se algum arquivo não puder ser apagado, ele avisa quais foram antes de fechar.
- Você também pode apagar a pasta `memory/` manualmente, com o programa fechado.

## Fora da pasta de dados

- **Abrir ao entrar no Windows** (desligado por padrão) grava uma entrada em
  `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, só para o seu usuário.
- Um arquivo de trava na pasta temporária do sistema impede abrir duas cópias. Não contém dados seus além do
  número do processo e do nome do computador.
- **Segundo cérebro (Obsidian)** (desligado por padrão): se você ligar e escolher a pasta do seu vault, o pet
  escreve em Markdown, dentro de `Pestinha/<pet>/`, o diário do dia (horário + categoria do evento, como
  "cutucada" ou "entrou no cantinho"), um resumo do que ele aprendeu e a ficha dele. Ele só escreve —
  nunca lê nada do vault — e nunca grava nome de programa nem título de janela. Para apagar, basta apagar
  a pasta `Pestinha/` dentro do vault; "Apagar todos os dados" não toca nela, porque ela é sua.

## Controle

- Cada permissão pode ser desligada na tela de configurações; desligar uma permissão também recolhe o que
  já estava na tela.
- O atalho **Ctrl + Alt + Shift + B** desliga tudo na hora, e ele continua desligado até você religar.

## Música e letras

- O cartão mostra somente o Spotify, pela sessão de mídia do Windows (outros players, como o navegador, são ignorados).
- Letras, por padrão, vêm da tela de letras do próprio Spotify (acessibilidade do Windows), só em memória.
- **Letras online (desligado por padrão):** ao ligar, o título, o artista, o álbum e a duração da faixa são enviados ao **lrclib.net**, uma vez por faixa, para obter a letra com o tempo de cada linha. Nada sobre você é enviado. Desligue em Controles → Aparência da ilha ou no botão "Online" do cartão.
- A aba Música não captura nem transcreve o áudio reproduzido. O Parakeet continua disponível para voz e ditado pelo microfone.
- O volume do cartão atua só na sessão de áudio do Spotify; não altera o volume geral.

## Ilha compacta

Funções opcionais, abertas só quando você usa a aba correspondente:

- **Calendário/lembretes** (`memory/lembretes.json`), **notas** (`memory/notas.md`), **recentes da busca** (`memory/busca_recentes.json`) e **prateleira** (`memory/prateleira.json`, só os caminhos; os arquivos não são copiados) ficam no PC.
- **Tempo de tela** (`memory/tempo_tela.json`): nome do programa em primeiro plano e o tempo de uso por dia, guardados por 8 dias.
- **Clipboard** (desligado por padrão): ao ligar, o texto que você copia é guardado em `memory/clipboard.json` (até 60 itens; fixados ficam). Não ligue se você copia senhas.
- **Wallpapers:** as fotos vêm do picsum.photos (fotos do Unsplash, licença livre); as imagens baixadas ficam em `memory/wallpapers/`. "Suas imagens" e o Wallpaper Engine são lidos só no PC; os itens do Wallpaper Engine são abertos pelo próprio programa.
- **IA:** os botões só abrem o site escolhido no seu navegador. **Busca** só abre o que ela listou.
- **Gerenciador de tarefas:** encerrar um programa pede confirmação, e processos do sistema não podem ser encerrados por ali.
