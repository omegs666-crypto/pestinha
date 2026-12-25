# Hub: posebne abe za Bryana i Jorgea (2026-12-25)

Grupa "Personas" razdvojena u dve abe — svaka persona dobija sve svoje opcije
(uključujući one koje su postojale samo na starom "Painel" ekranu ili na
inicijalnoj tela dozvola, a nikad nisu bile u Hubu).

## Aba Bryan (pet na ekranu)
- Kartica persona: ime + dugmad Cutucar/Carinho; izbor lika (pet picker)
- Sessão: Pestinha ligado, Abrir ao entrar no Windows, Pausar o pet (novo),
  Um persona só / mora na ilha (novo)
- Travessuras: travessuras, memes, fotos, bilhetes
- Interação: cutucar, carinho, arrastar, pousar em janelas
- Brincadeira: Bolinha (novo), Fogos de artifício (novo)
- Contexto: Aparecer em tela cheia (novo), Registrar minha rotina (novo)
- Voz: Falar em voz alta (novo) + seletor "Como ele fala" — Voz do Windows /
  TTS local / LLM local (novo, voz_modo)
- Segundo cérebro (Obsidian) (novo)
- Teste: modo teste, mostrar emoção (novo)

## Aba Jorge (mente / pet_mente)
- Kartica persona + "Conversar" (otvara chat)
- Seletor "Quem é a mente" (pet_mente) — menja se odmah (_carregar_mente)
- Chat e escuta: Ouvir "Ok Nucleo", Analisar imagens
- Respostas: Responde pela IA (mente_llm, novo), IA pode criar arquivos (novo)
- Voz: Narrador comenta (novo)
- Sessão: Modo avião — sem Ollama (novo, runtime toggle)

## Tehnički
- `HUB_CHAVES` proširen: pet_mente, mente_llm, ia_arquivos, pausado, offline,
  narrador, bolinha, fogos, tela_cheia, rotina, segundo_celebro, voz, voz_modo,
  ilha_solo, modo_teste, mostrar_emocao
- `hub_definir`: specijalne grane za pet_mente (validacija + reload mente),
  voz_modo (sistema/tts/llm), pausado (toggle_pause, idempotentno),
  offline (runtime + cancel_chat), narrador (narrador_ligado)
- `snapshot()`: novi parametri uključeni u stanje
- hub.js: nazivi aba dinamički (ime izabranog lika), podrška `secao` polja,
  novi `tipo: 'escolha'` (linhaOpcao) za liste sa opcijama,
  `linhaPersonagem` generalizovan (campo pet_escolhido/pet_mente)
- Testovi: test_abas_bryan_e_jorge..., test_hub_definir_personas_novas_chaves,
  e2e test_abe_bryan_i_jorge_u_hubu_prikazuju_opcije_persona
