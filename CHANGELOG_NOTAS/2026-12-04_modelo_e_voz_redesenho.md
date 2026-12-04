# Escolha de modelo e redesenho do bloco de voz

Modelo do chat
- O padrão continua sendo o `lfm3-omni`. A escolha salva em `localStorage` (`pestinha.modelo`) passa a valer se o modelo ainda estiver baixado; sem escolha, usa o `lfm3-omni`; sem ele, o primeiro modelo local.
- Antes, `aoModelos` sempre forçava o `lfm3-omni` e desativava o seletor. O seletor agora fica ativo sempre que há modelos instalados.

Bloco de voz (menu ⋮)
- Título "Voz do Jorge" em caixa alta, como os rótulos dos cartões.
- Controle segmentado Masculina | Feminina, com `aria-pressed`. O `select` continua na página, oculto, e continua sendo a fonte dos dados (`ficha-tts`), então o fluxo de gravação não mudou.
- Aviso de download da voz fixa (Kokoro) em linha única, com o botão "Baixar" no padrão de pílula.

Botão ⋮
- Botão circular de 34 px, com ícone SVG de três pontos centralizado (antes era um caractere de texto, que ficava fora do centro).

Testes
- `test_voz_segmentada_e_escolha_de_modelo_no_menu`: dois botões de voz, select oculto e seletor de modelo habilitado.
- Corrigido um erro introduzido durante a edição: o botão "Atualizar modelos" tinha saído do menu.

Limites
- Não houve validação visual; as checagens são estruturais e de comportamento.
- A troca de modelo ainda não tem uma seção própria nas configurações; o padrão fica salvo na escolha do chat.
