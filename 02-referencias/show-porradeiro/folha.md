# Folha de estilo: show porradeiro

> Show de grime/trap/funk com bate-cabeça, até 45 s, vertical. A forma saiu do BRIME! no Sesc Belenzinho:
> 14 versões entre 29 e 30/11/2026, e o FINAL foi aprovado com "finalmente temos, ficou muito bom". Vale em
> todo show com essa pegada. Pra show calmo, use a folha do `show-acelerado`.

Exemplo pronto, copiado pra skill porque o 05-trabalho fica fora do git: `exemplos/show-porradeiro-roteiro.py`
(o roteiro) e `exemplos/show-porradeiro-compor.py` (as peças). Também ficaram lá `motion-logo3d.js`,
`motion-abertura-logo3d.html` e `motion-player-audio.html`. A história completa, versão a versão, está no
`PREFERENCIAS.md` (29-30/11).

## 01. Planos

**"Cada batida é uma imagem nova. A imagem é do som que toca."**
- Abertura: uma pergunta da própria música vira a legenda (ex.: "e hoje qual vai ser?"). A resposta é o logo
  do artista em 3D, com o nome e o local.
- Apresentação dos artistas: só zoom neles e recorte arrastado chegando na batida. Nada de nome escrito.
- Quando o ao vivo casa com a música, o take ROLA com o som dele antes de voltar pros cortes. A contagem ao
  vivo ("1, 2, 1, 2, 3") vai sem corte, com um flash em cada número.
- Valorizar o que é raro: bandeira, gente em cima da galera, moleque no ombro. Entra recortado e com foco.
- Fim em P&B, num plano aberto com todo mundo. Depois a fala do artista até o fim ("São Paulooo") e o setlist
  em vídeo, sem marcar música.
- Take parecido demais cansa. Variar com espelho, multiplicação 1→2→4→9→4→1, caleidoscópio, duotone na cor
  da marca e giro, um truque por pancada.

## 02. Corte, zoom e ritmo

**"Corte e pulso só em pancada MEDIDA na mistura."**
- `ferramentas/picos_percussao.py` dá os picos da percussão; o grave de 808 (subida ≥ 6 dB abaixo de 120 Hz)
  também conta como pancada. Nunca grade de semicolcheia: o funk é balançado e o 808 não marca.
- Sequência de 808 ("tum tum tum") = corte seco em cada um, no mesmo take, trocando zoom e lado. A virada
  leva a luz nos ataques do grave.
- Ao vivo casado com o estúdio pelo `ferramentas/atraso_ao_vivo.py` (GCC-PHAT). Confirmar com algo que não
  se repete.
- Trecho da música que se repete: achar a repetição por correlação de mel e ESPELHAR os cortes e efeitos da
  1ª vez. Se ler no olho, sai 1 batida errado.
- Corte no quadro mais próximo do pico (round, não floor).
- Antes de mandar: `qa_cortes_picos.py plano.json final.mp4` tem que dar 0 fora da pancada, no final e no
  envio.
- Até ~45 s. Pulo de música só entre trechos que se repetem, na barra.

## 03. Fonte, cor e legenda

**"Sem legenda na música. A marca na letra dela."**
- Nada de letra, nome, contagem ou "agacha aí" na tela. Só a pergunta da abertura e o título com o local.
- A marca do artista vai na fonte e no desenho ORIGINAIS: comparar lado a lado com a arte, letra por letra.
  No BRIME foi Archivo Italic 800 no amarelo #FFD21F, sem borda.
- A legenda da abertura vai na paleta da marca, sem borda e escrita como ele falou (no BRIME, toda em
  minúscula).
- Look de filme quente com grão. No scratch/reverse da música entra o `psicodelico` (degradê louco), a
  imagem voltando, glitch e aberração, igual em todas as vezes.

## 04. Motion

**"Tudo que se move CHEGA na batida."**
- Logo 3D extrudado do vetor girando (`motion-logo3d.js`) na abertura, no drop e no fecho.
- Elemento do clipe oficial no lugar de gráfico inventado: no BRIME, o player de mensagem de voz. A barra
  anda reta do começo ao fim e toca o blip `proximo_audio`.
- "Arrasto" é o RECORTE do elemento em destaque, sem fundo, chegando e PARANDO na batida, que é quando o
  fundo aparece. A peça é o `compor.py recorte`.
  - Pode chegar pelo lado ou em curva, subindo de baixo com rastro na cor da marca (`de='curva'`).
  - O recorte fica ATRÁS do motion.
- "Dá um foque nele" = pessoa acesa e fundo apagado, sem cor e desfocado (`compor.py foco`).
- Máscara:
  - BiRefNet (`'gente'`) pra palco escuro, quando há RAM;
  - u2net_human_seg (`'humano'`), leve, pra camiseta clara;
  - por cor pra bandeira;
  - usar o quadro NÍTIDO do próprio corte.
- Motion não cobre texto.

## 05. Música e som

**"A música do estúdio manda; o ao vivo entra casado."**
- Recorte da música corrido, com pulo só entre partes iguais.
- Som de arrasto bem baixo (-25 dB) e diferente a cada vez (`sopro_a/b/c`).
- -14 LUFS, pico ≤ -1. O envio sai em 2 passadas a 4800k, abaixo de 30 MB.

## 06. Nunca

- Corte fora da pancada, ou pulso no tempo reto.
- Quadro inteiro deslizando como "arrasto", ou troca de cor de bandeira.
- Cartão em canto, faixas deitadas, foto parada com zoom e foto logo depois do bate-cabeça.
- Moldura de filmadora/OSD, data na tela, borda de figurinha no recorte.
- Plano sem ninguém visível (luz estourada, tranco de câmera): escolher a entrada quadro a quadro.
- Mexer no enquadramento de trecho que ele já aprovou.
