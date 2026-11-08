# Preferências do Vinicius (valem pra todo vídeo)

A skill `editar-video` lê este arquivo antes de planejar qualquer edição. O que
estiver no pedido do vídeo (`03-pedidos/<video>.md`) ganha deste arquivo.

## Duração e escolha de takes

- **Até 1 min.** Sem encher linguiça: se poucos takes contam a história, o vídeo
  fica mais curto e tá tudo certo.
- **Não precisa usar todos os brutos.** Usar só o que for pertinente; take ruim,
  repetido ou sem sentido fica de fora.

## Música

- **Corte de imagem NA BATIDA**, no pulso que se sente (semínima), e nunca
  na sílaba do canto. Em R&B a voz é sincopada; cortar na palavra dá a sensação
  de "desconexo" que ele reprovou na v1. Rajada só em colcheia, e de propósito.
- **Letra na tela tem que bater com o que está tocando.** Tirar a letra da voz
  isolada (`separar_voz.py` + `transcrever.py --musica`). O whisper em cima da
  música erra o tempo e chega a inventar verso.
- Pode **cortar a música e pular partes**, desde que seja harmônico. Padrão:
  **trecho corrido**. Se precisar pular, só entre partes que se repetem (refrão
  1 -> refrão 3) no mesmo ponto do compasso, sem dar pra perceber.
- **Público cantando OUTRA música no meio = não** ("nada a ver"). Áudio do
  público só se for a MESMA música, sincronizada. Aplauso no fim pode.
- **Procurar SEMPRE o vídeo do show com ele cantando a música do fundo** e
  encaixar no refrão (pedido dele na v3). Usar o som ao vivo (público +
  artista) por cima do estúdio, e cortar entre as repetições do refrão como
  troca de ângulo com a boca batendo.
- Pode colocar **efeitos sonoros** (obturador, reverso entrando no tempo 1).
- A música às vezes vem baixada de vídeo (ex.: `AudioCleaner_Download_...mp3`):
  só extrair o áudio.

## Visual

- Liberdade criativa: filtro de **câmera vintage**, filtros em alta, **mexer nas
  cores**, **sobreposições**. Pode explorar coisas diferentes das referências
  quando fizer sentido com a proposta e com o material disponível.
- **O forte é o motion** (elogiado: "muito bom, não tem jeito"). O fraco é a
  escolha de corte: corte tem que fazer sentido com o que se ouve, não só cair
  na batida.
- **Ele gosta de edit CARREGADO** ("dá uma piracutaia"):
  - troca de ângulo, zoom, motion, efeito visual;
  - **bastante legenda com fonte diferente**: frase a frase, mudando a
    fonte conforme o peso da palavra.
  - Edit limpo e simples foi reprovado.
- Show calmo (R&B) com referência de edit acelerado: manter os pontos
  característicos do acelerado, adaptados ao clima da música
  (ver `02-referencias/show-acelerado/notas.md`).

## Marca

- **Sem marca/logo própria por enquanto.** Não inventar cartela de marca.
- Quando o vídeo é de **evento**, às vezes ele coloca a **logo do evento só no
  começo** (antes do vídeo). Perguntar se tem logo do evento quando o vídeo for
  de evento; se não tiver, seguir sem.

## Entrega

- mp4 pronto pra postar (nada de projeto de editor).
- Sem emoji em nada (texto na tela, nomes, avisos).

## Aprendizados de cada vídeo

Cada vídeo entregue deixa aqui o que funcionou e o que ele pediu pra mudar,
com a data.

### 03/11/2026 — show R&B "Tons de Marrom" (Ryan Fidelis, Sesc Pompeia)

- Brutos vieram num zip "Fotos do iCloud" (vídeos 720p SDR + fotos 360x480 e
  algumas em alta). Tinha foto do **setlist**: virou a abertura (marca-texto
  na linha da música) e deu nome/local/data pro fecho.
- A música dele não estava em nenhum clipe (`alinhar_ao_vivo` sem encaixe).
  Na v1, o respiro com o público cantando outra música foi reprovado.
- Letra amarrada à imagem (P&B no "dia cinza", close no "teu olho", mensagem
  digitada no "não me liga mais", reverso no "voltar atrás").
- **v1 (53 s, reprovada):** pré-refrão + refrão 1 + parada de fita + público
  cantando outra música + fim do refrão 3. Retorno dele:
  - cortes desconexos da batida (estavam na sílaba, sincopados);
  - o público cantando outra música "nada a ver";
  - "nada, nada, mais nada" fora do lugar (era verso inventado pelo whisper).
  - "Os takes tão ok."
- **v2 (43,6 s):**
  - música corrida de "de ouvir teu som" até o "nada, mais nada" do refrão 1,
    com fade no instrumental e aplauso de verdade embaixo;
  - todo corte numa semínima da grade medida (138 BPM, pulso de 69), conferido
    no mp4 com `qa_cortes.py`: desvio entre -28 e +3 ms;
  - letra da voz isolada;
  - mesmos takes;
  - a cor volta no "flores" sem corte, dentro do mesmo plano.
- **Retorno da v2:** "não gostei, tá muito simples". Ele achou os takes ruins,
  mas reconheceu que o material limita ("o show é paradão mesmo"). Deixou
  assim por enquanto.
- **Lição pro próximo:** consertar sincronia (batida e letra) não pode custar
  a cara do edit. A v2 acertou o tempo, mas tirou demais: sem respiro, sem
  rampa de velocidade forte, poucos efeitos.
  - Show parado com take fraco pede MAIS edição, não menos: sobreposição/dupla
    exposição, rampa de velocidade, zoom de batida, tela dividida, texturas,
    transições na batida, e mais texto/tipografia como elemento visual.
  - Tudo isso sempre na grade e com a letra certa.
  - Na dúvida, mandar 2 caminhos de prévia curta antes do final.
- **Pedido da v3:** "bota mais edição, troca de ângulo, zoom, efeito visual,
  motion, mais legenda com fonte diferente, acha o vídeo do show cantando a
  música e encaixa no refrão, dá uma piracutaia".
- **v3 (43,6 s):**
  - IMG_2773 achado pela letra: setlist + horário + troca de figurino.
  - 3 tomadas sincronizadas do refrão (bateria 0,85 com o estúdio; mesmo tom
    pela voz).
  - Refrão inteiro com o som do show por cima e o estúdio abaixado; no "por
    favor não me liga mais" o público canta.
  - Pulso de zoom em toda semínima; faixas 3h com 3 tomadas no "tanto fez";
    glitch e inversão no "B.O."; caleidoscópio e rebobinar no "voltar atrás";
    duotone na "solidão"; dupla exposição; strobe na subida.
  - ~30 legendas em 9 fontes.
- **v3 APROVADA:** "ficou bem maneiro agora, gostei dos cortes, da edição,
  da legenda, ficou top, deixa salvo esse aí".
  - **Este é o padrão de referência pros próximos shows:**
    `05-trabalho/2026-11-03-show-rnb/roteiro.py` (cópia em
    `skill/editar-video/exemplos/show-roteiro.py`).
  - Entregue em `06-saida/2026-11-03-show-rnb/final.mp4` (apagado em 07/11
    junto com os brutos, a pedido dele; o roteiro ficou em
    `skill/editar-video/exemplos/show-roteiro.py`).
- **v4 (07/11/2026), pedido dele: "melhora aquele vídeo".** A v3 aprovada
  continua igual (roteiro-v3.py), mais motion do HyperFrames em 4 momentos:
  - "tons de MARROM" letra a letra em dourado;
  - a conversa do "por favor não me liga mais" digitada e enviada no tempo do
    canto, com "Entregue";
  - "nada, mais nada" em neon que acende piscando;
  - "Ryan Fidelis" se escrevendo no fecho.
  - Sem retorno específico da v4; o elogio ao motion veio no vídeo seguinte.

### 07/11/2026 — Tyler, The Creator no Lollapalooza Brasil (22/03/2026)

- Ele mandou o bruto (zip com 136 vídeos + 71 fotos) e **o edit que ele mesmo
  fez**: "replica, faz igual ou melhor, mantém a essência, o storytelling, o
  conceito".
- Sem legenda, exceto em momentos específicos: "Are we still friends?" em
  destaque (letra vazada com o vídeo dentro) e a fala dele traduzida.
- A música de fundo do edit dele era AO VIVO dos brutos ("Ring Ring Ring" ao
  vivo + falas do show), não de estúdio. Pedi o mp3 de estúdio e ele não
  mandou; segui com o ao vivo, como no dele.
- **Ideia chave aprovada:** o show é uma ligação.
  - O Tyler liga, você atende e ouve o "Hello" dele.
  - As regras do telão viram 3, 2, 1, e "DON'T TAP THE GLASS" trinca a tela.
  - Depois vêm "Oi, Brasil!" e o título.
  - "Ring Ring Ring" ao vivo, com closes no "I miss your touch".
  - "Are we still friends?".
  - O público xinga, e a fala dele chega como mensagem traduzida.
  - Fogo no refrão.
  - Despedida e "Chamada encerrada · 1:25:24".
- **Retorno: não gostou.**
  - "Vários cortes nada a ver."
  - "A parada das fotos ruim também": fotos paradas com zoom no meio da
    montagem ficaram com cara de slideshow.
  - "No motion você é muito bom, não tem jeito; nos cortes e no ajeitar tem
    muita coisa pra ajustar, a gente vai se alinhando."
- **Leitura pro próximo:**
  - O que funcionou no Tons de Marrom v3 foi o show DAQUELA música, com a boca
    batendo e tomadas da mesma frase.
  - No Tyler eu cortei a cada 1-2 batidas entre clipes de músicas e momentos
    diferentes (fogo de uma, telão de outra, foto), só porque eram bonitos. Com
    a música, ficou aleatório.
  - Próxima vez:
    - menos pulo de clipe;
    - planos que pertencem ao momento do som;
    - foto só se ele pedir;
    - quando ele manda o edit dele, partir dos cortes DELE (mesmos takes e
      tempos) e melhorar em cima, em vez de remontar do zero.
- Esses dois vídeos eram **teste/benchmark**: ele não quer gastar tempo
  ajustando vídeo que já fez. Quando for um show de verdade, ele itera.
  Conteúdo apagado em 07/11/2026; ficaram só o aprendizado, as ferramentas e
  os modelos.

