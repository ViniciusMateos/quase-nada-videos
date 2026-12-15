# Changelog

## [1.2.0] — 2026-12-15

Modo peças do brechó, show porradeiro e corte medido na pancada que se ouve,
não mais na grade reta.

### Adicionado
- feat: modo peças do brechó com corte seco e índice
  (frente, costas e etiqueta de cada peça, vídeo desespelhado, índice numerado
  e versão em qualidade máxima)
- feat: modelo de show porradeiro com recorte, logo 3D e player
- feat: corte e QA pela pancada medida na música
  (picos da percussão na mistura, QA no áudio do próprio mp4, atraso do ao vivo
  pela onda)
- feat: motor com transições de câmera, foto na batida e novos efeitos
  (chicote, mergulho, giro, luz, luma, tampa, arrasto e curva; multiplicação,
  cartão, scratch, psicodelico e sons novos)

### Corrigido
- fix: storyboard não quebra mais com efeito sonoro de arquivo

### Documentação
- docs: skill e README com o modo peças e as ferramentas novas

### Manutenção
- chore: fonte TikTok Sans e hub de canais fora do git

## [1.1.0] — 2026-11-07

Motion de verdade (HyperFrames), storyboard antes do render, estilo por link e
o caminho pra partir de um edit dele. Aprendizados de dois vídeos de teste
(o conteúdo deles foi apagado; ficaram ferramentas e modelos).

### Adicionado
- feat: motor com camadas de motion, transparência e novos efeitos
  (dupla exposição, espelho/caleidoscópio, câmera andando, faixas, entradas
  de zoom/giro/glitch, pulso, borrão, glitch, strobe, inversão, duotone,
  desfoque de fundo, letra vazada, sons de glitch e telefone)
- feat: storyboard pra aprovar antes do render
- feat: estilo por link, origem do áudio de um edit e folha de estilo
- feat: motion com HyperFrames e modelos de bloco (card de passo, tela de
  chamada, vidro trincando, mensagem, chamada encerrada, neon, assinatura)

### Documentação
- docs: aprendizados dos testes na skill, preferências e README

## [1.0.0] — 2026-11-04

Primeira versão: modo `show` de ponta a ponta, validado no 1º vídeo real (recap
de show R&B, aprovado na v3).

### Adicionado
- feat: ferramentas de análise de música, brutos, letra e ao vivo
  (grade de batida fixa medida na bateria, voz isolada com MDX-Net ONNX,
  transcrição com tempo por palavra, ao vivo achado pela letra e cravado
  compasso a compasso)
- feat: motor de render a partir do plano e QA de cortes na batida
  (cortes, zoom, motion, dupla exposição, faixas, filmadora, pulso de zoom,
  glitch, strobe, duotone, textos animados, mix música + ao vivo + SFX a
  -14 LUFS)
- feat: skill editar-video com o fluxo do modo show

### Documentação
- docs: plano e pesquisa de campo do projeto
- docs: README e preferências de edição

### Manutenção
- chore: estrutura de pastas e gitignore só com estrutura e padrões
