# 2026-11-30 — Remove o Laboratório MLP; rede viva no Monitor neural

## Remoção do Laboratório MLP
- Apagados `pestinha/ui/lab_mlp.py` e `tests/test_lab_mlp.py`.
- Removidos o painel da bandeja e do menu do pet, o botão da ilha, a chave `"mlp"` do gerenciador de
  painéis e do bridge, e os testes de painel que o usavam.
- `pestinha/core/mlp.py` (matemática da rede de exemplo) ficou no repositório, sem uso na interface.
  Pode ser apagado depois, junto com `tests/test_mlp.py`, se você não quiser mais o módulo.

## Rede viva no Monitor neural
- Os quadrados do raster foram substituídos por uma visão da rede real do pet: colunas de sensores
  (cyan), interneurônios (magenta) e motores (amarelo), com as conexões reais do cérebro
  (`CONNECTIONS`) desenhadas como fibras curvas.
- Pulsos só nascem quando uma população dispara de verdade (intervalos de 10 ms do raster); a
  probabilidade do pulso segue a intensidade do disparo. Conexões inibitórias aparecem em vermelho.
- Os botões de impulso forçado (cutucada, carinho, etc.) continuam no painel e agora aparecem como
  sinais na rede.
- Validação: rodei o cérebro com estímulos e confirmei na imagem que os canais de movimento,
  novidade e cutucada acendem e propagam pulsos pelas conexões.

## Testes
- Suíte completa: 568 aprovados, 5 ignorados.
