"""Roteiro do edit "Tons de Marrom" (Ryan Fidelis, Sesc Pompeia 10/09/2026) — v4.

v4 = v3 aprovada + motion do HyperFrames em 4 momentos (o resto igual): "tons de
MARROM" letra a letra, a conversa do "por favor não me liga mais" digitada e
enviada no tempo do canto, "nada, mais nada" em neon e a assinatura do fecho.
A v3 aprovada fica em roteiro-v3.py.

Gera plano.json pro renderizar.py. Retorno da v2: "tá muito simples" -> v3 com
mais edição (troca de ângulo, zoom, motion, efeito), mais legenda com fonte
diferente, e o SHOW DE VERDADE no refrão.

- Relógio mestre = tempo da música de estúdio (grade.json: 138 BPM, pulso 69,
  tempo 1 = semínima k com k % 4 == 1). Corte só em semínima/colcheia.
- O IMG_2773 é "Tons de Marrom" ao vivo (achado pela letra; a banda toca com a
  base, bateria correlaciona 0,85 com o estúdio, mesmo tom pela voz). Tem 3
  tomadas sincronizáveis com o refrão 1 do estúdio (encaixe-2773.json, medido
  compasso a compasso):
    T1 = fim do refrão 1 ao vivo  (ao vivo = estúdio - 62,12)
    T2 = refrão 2 ao vivo         (ao vivo = estúdio + 0,47..0,52)
    T3 = refrão 3 ao vivo         (ao vivo = estúdio + 21,36)
  Cortar entre elas = troca de ângulo com a boca batendo.
- Áudio: estúdio inteiro por baixo; no refrão entra o som AO VIVO (público +
  ele) por cima e o estúdio abaixa; no "por favor não me liga mais" o estúdio
  some mais (o público canta). Fim com o "nada, mais nada" ao vivo + aplauso.
- Letra com tempo da voz isolada (letra.json).
"""
import json
import math
from pathlib import Path

import numpy as np

AQUI = Path(__file__).parent
FPS = 30
G = json.loads((AQUI / 'grade.json').read_text(encoding='utf-8'))
Q, F0 = G['seminima_s'], G['fase_seminima_s']
INI = 34.40   # uma colcheia antes do "De ouvir teu som"
FIM_M = 78.04
DUR = round(FIM_M - INI, 3)
VIVO = 'IMG_2773.MP4'
FILM_DATA = 'SET. 10 2026'

_enc = json.loads((AQUI / 'encaixe-2773.json').read_text(encoding='utf-8'))
_ajuste = {}
for nome, take in (('refrao1_fim', 'T1'), ('refrao2', 'T2'), ('refrao3', 'T3')):
    ks, offs = zip(*[(k, o) for k, o, _ in _enc[nome]])
    _ajuste[take] = np.polyfit(ks, offs, 1)


def q(k):
    """Tempo (s da música) da semínima k; k fracionário = colcheia."""
    return F0 + k * Q


def saida(m):
    return m - INI


def corte(k):
    """Plano novo no quadro em que a batida cai (0-33 ms antes)."""
    return math.floor(saida(q(k)) * FPS) / FPS


def palavra(m):
    return round(saida(m) - 0.05, 3)


def vivo(take, m):
    """Tempo no IMG_2773 que toca junto com o tempo m da música."""
    k = (m - F0) / Q
    return round(m + float(np.polyval(_ajuste[take], k)), 3)


def sinc(take, k, **x):
    """Plano do ao vivo sincronizado (boca batendo) começando na semínima k."""
    x.setdefault('nota', f'{take}: ao vivo sincronizado, boca batendo')
    return (k, VIVO, vivo(take, corte(k) + INI), x)


# (semínima do corte, fonte, ini na fonte, extras) — cada plano vai até o corte seguinte
CORTES = [
    # ---- abertura (estúdio): "de ouvir teu som / me chamando de amor"
    (None, 'IMG_2808.JPEG', 0, dict(modo='polaroide', largura=0.7, zoom=[1.0, 1.12], giro=[-5, -2], foco=[0.5, 0.47],
                                     marca=dict(caixa=[136, 299, 230, 315], t0=0.3, d=0.45))),
    (41, 'IMG_2774.MP4', 80.0, dict(zoom=[1.1, 1.25], foco=[[0.45, 0.5], [0.55, 0.45]], entrada='zoom')),
    (43, 'IMG_2779.MP4', 36.0, dict(zoom=[1.05, 1.2], foco=[0.5, 0.42], curva='suave',
                                    sobrepor=dict(fonte='IMG_2774.MP4', ini=64.0, opacidade=0.45, zoom=1.2, espelho=True))),
    # "agora é solidão": sozinho na fumaça, duotone gelado, câmera abrindo
    (45, 'IMG_2748.MP4', 62.0, dict(zoom=[1.35, 1.0], foco=[0.5, 0.5], curva='suave')),
    # "e tudo que eu fiz por nós": 3 faixas entrando por colcheia
    (47, 'grade', 0, dict(layout='3h', celulas=[
        dict(fonte='IMG_2739.MP4', ini=100.0, zoom=1.0, foco=[0.5, 0.35]),
        dict(fonte='IMG_2732.MP4', ini=40.0, zoom=1.0, foco=[0.5, 0.3]),
        dict(fonte='IMG_2772.MP4', ini=88.0, zoom=1.0, foco=[0.5, 0.35])])),
    (49, 'IMG_2766.MP4', 20.0, dict(zoom=[1.15, 1.3], foco=[0.5, 0.55], entrada='chicote')),
    # "parece ser em VÃO": glitch
    (50, 'IMG_2775.MP4', 60.0, dict(zoom=[1.0, 1.1], foco=[0.5, 0.4])),
    # ---- pré-refrão: "e o dia fica cinza" em P&B
    (51, 'IMG_2732.MP4', 26.2, dict(pb=True, zoom=[1.08, 1.18], foco=[0.5, 0.42])),
    (52, 'IMG_2774.MP4', 20.0, dict(pb=True, zoom=[1.25, 1.1], foco=[0.5, 0.5])),
    (53, 'IMG_7179.MP4', 36.6, dict(pb=True, zoom=[1.0, 1.1], foco=[0.5, 0.45])),
    # "e as flores em": cor volta no "flores" dentro do mesmo plano
    (54, 'IMG_2739.MP4', 41.53, dict(pb=True, zoom=[1.0, 1.04], foco=[0.5, 0.35])),
    (55, 'IMG_2739.MP4', 42.4, dict(zoom=[1.14, 1.0], curva='soco', foco=[0.5, 0.35])),
    (56, 'IMG_2732.MP4', 54.0, dict(zoom=[1.0, 1.12], foco=[0.5, 0.42])),
    # "me sinto perdendo o meu chão": a câmera gira
    (57, 'IMG_7220.MP4', 42.6, dict(zoom=[1.08, 1.25], giro=[0, -10], curva='suave', foco=[0.5, 0.45])),
    (59, 'IMG_2778.MP4', 76.0, dict(zoom=[1.1, 1.2], foco=[0.5, 0.4], entrada='giro')),
    # subida: público (strobe + riser)
    (60, 'IMG_2765.MP4', 54.0, dict(zoom=[1.0, 1.15], foco=[0.5, 0.5])),
    # ---- REFRÃO AO VIVO (boca batendo, 3 tomadas)
    sinc('T2', 61, zoom=[1.55, 1.35], curva='soco', foco=[0.44, 0.55]),
    sinc('T3', 62, zoom=[1.4, 1.5], foco=[0.5, 0.55], espelho='h'),
    sinc('T2', 63, zoom=[1.3, 1.5], foco=[0.45, 0.55]),
    # "teu olho": close de verdade
    (64, 'IMG_7179.MP4', 68.0, dict(zoom=[1.15, 1.3], foco=[0.45, 0.35], curva='soco')),
    # "tanto fez, tanto faz": 3 faixas, 3 momentos dele cantando a mesma frase
    (65, 'grade', 0, dict(layout='3h', celulas=[
        dict(fonte=VIVO, ini=vivo('T2', corte(65) + INI), zoom=1.3, foco=[0.55, 0.45]),
        dict(fonte=VIVO, ini=vivo('T3', corte(65) + INI), zoom=1.6, foco=[0.55, 0.45]),
        dict(fonte=VIVO, ini=vivo('T2', corte(65) + INI), zoom=2.1, foco=[0.55, 0.4], espelho=True)])),
    # "nós dois"
    sinc('T3', 67, zoom=[1.2, 1.35], foco=[0.5, 0.45], entrada='giro'),
    # "e esse B.O.": de frente, glitch + inversão
    sinc('T2', 68, zoom=[1.05, 1.18], foco=[0.5, 0.4], entrada='glitch'),
    # "deixa pra depois": filmadora (hora real do clipe)
    sinc('T2', 69, moldura='filmadora', osd=dict(hora='PM 9:54', data=FILM_DATA, contador_ini=3900), foco=[0.5, 0.42]),
    # "pra depois" (eco): stutter
    (71, VIVO, vivo('T2', corte(71) + INI), dict(stutter=dict(trecho=0.2, vezes=3), zoom=[1.1, 1.25], foco=[0.5, 0.4])),
    sinc('T1', 72, zoom=[1.1, 1.2], foco=[0.42, 0.45]),
    # "por favor não me liga mais": o público canta
    (73, 'IMG_2779.MP4', 108.5, dict(zoom=[1.0, 1.1], foco=[0.5, 0.5])),
    sinc('T1', 74, zoom=[1.05, 1.15], foco=[0.45, 0.45]),
    sinc('T2', 75, zoom=[1.0, 1.15], foco=[0.5, 0.42], curva='suave'),  # braço pro céu
    (76, 'IMG_2793.MP4', 20.0, dict(zoom=[1.15, 1.3], foco=[0.7, 0.75])),  # celulares filmando
    # "eu não quero voltar atrás": caleidoscópio e rebobinar
    sinc('T2', 77, zoom=1.2, foco=[0.4, 0.45], espelho='caleido'),
    (78, 'IMG_2766.MP4', 38.2, dict(vel=-1.0, zoom=[1.1, 1.0], foco=[0.5, 0.45])),
    sinc('T3', 79, zoom=[1.25, 1.4], foco=[0.55, 0.45]),
    # "tudo que falou não vale mais": a voz dele no fim do refrão 1
    sinc('T1', 81, zoom=[1.6, 1.45], foco=[0.6, 0.5], curva='soco'),
    sinc('T2', 82, zoom=[1.45, 1.6], foco=[0.4, 0.55]),
    # "nada, mais, nada"
    sinc('T1', 83, zoom=[1.75, 1.55], foco=[0.58, 0.5], curva='soco'),
    sinc('T2', 84, zoom=[1.5, 1.6], foco=[0.45, 0.55], espelho='h'),
    sinc('T1', 84.5, zoom=[1.9, 1.7], foco=[0.58, 0.48], curva='soco'),
    # fecho no tempo 1 do último "nada": banda agradecendo
    (85, 'IMG_2802.JPEG', 0, dict(modo='polaroide', largura=0.8, zoom=[1.0, 1.08], giro=[2.5, 1.0], foco=[0.5, 0.42])),
]


# nome de cada cena no storyboard (semínima onde ela começa)
CENAS = [(0, 'Abertura: setlist'), (41, 'De ouvir teu som'), (45, 'Solidão'), (47, 'Tudo que eu fiz'),
         (51, 'O dia fica cinza'), (55, 'Flores em tons de marrom'), (57, 'Perdendo o meu chão'), (60, 'Subida'),
         (61, 'Refrão ao vivo: o que eu vi'), (65, 'Tanto fez, tanto faz'), (68, 'B.O. deixa pra depois'),
         (73, 'Por favor não me liga mais'), (77, 'Voltar atrás'), (81, 'Não vale mais'), (83, 'Nada, mais nada'),
         (85, 'Fecho: banda agradecendo')]


def planos():
    out = []
    for i, (k, fonte, ini, extra) in enumerate(CORTES):
        t = 0.0 if k is None else corte(k)
        t1 = corte(CORTES[i + 1][0]) if i + 1 < len(CORTES) else DUR
        p = dict(t=round(t, 4), d=round(t1 - t, 4), cena=[n for k0, n in CENAS if (k or 0) >= k0][-1], **extra)
        if fonte == 'grade':
            p['tipo'] = 'grade'
            # cada faixa no quadro da sua colcheia (-1 ms: o arredondamento não empurra 1 quadro)
            for j, c in enumerate(p['celulas']):
                c['entra'] = round(corte(k + 0.5 * j) - corte(k) - 0.001, 4)
        else:
            p['fonte'] = fonte
            p['ini'] = ini
        if p.get('vel') == -1.0:  # de trás pra frente: lê o trecho invertido
            p['vel'] = 1.0
            p['reverso'] = True
        out.append(p)
    return out


IS, ANTON, BEBAS, MARKER = 'InstrumentSerif-Italic.ttf', 'Anton-Regular.ttf', 'BebasNeue-Regular.ttf', 'PermanentMarker-Regular.ttf'
GLITCH, NEON, VHS, PESADA = 'RubikGlitch-Regular.ttf', 'Monoton-Regular.ttf', 'VT323-Regular.ttf', 'ArchivoBlack-Regular.ttf'
CREME, AMBAR, AMARELO = '#FFF6EA', '#E3A869', '#FFD84D'


def tx(m, ate, texto, fonte, tam, pos, cor=CREME, anim='pop', **x):
    """Texto que entra na sílaba m (tempo da música) e sai em 'ate' (tempo de saída)."""
    t = palavra(m)
    return dict(t=t, d=round(ate - t, 3), texto=texto, fonte=fonte, tam=tam, cor=cor, pos=pos, anim=anim, sombra=True, **x)


TEXTOS = [
    tx(34.70, corte(43), 'de ouvir teu som', IS, 104, [0.5, 0.79], anim='subir'),
    tx(37.94, palavra(39.38), 'me chamando de', IS, 104, [0.5, 0.66], anim='subir'),
    tx(38.88, corte(45), 'AMOR', ANTON, 240, [0.5, 0.76], cor=AMBAR, anim='escala', brilho='#7A3E12'),
    tx(39.38, corte(47), 'agora é', IS, 104, [0.5, 0.38], anim='subir'),
    tx(40.14, corte(47), 'SOLIDÃO', BEBAS, 270, [0.5, 0.5], anim='escala', vazado=True),
    tx(41.26, corte(49), 'tudo que eu fiz por nós', MARKER, 84, [0.5, 0.5], cor=AMARELO, anim='letra', giro=-4),
    tx(42.86, corte(51), 'parece ser em', IS, 100, [0.5, 0.36], anim='subir'),
    tx(44.02, corte(51), 'VÃO', GLITCH, 300, [0.5, 0.5], anim='escala'),
    tx(45.72, corte(54), 'e o dia fica', IS, 110, [0.5, 0.36], anim='subir'),
    tx(46.48, corte(55), 'CINZA', ANTON, 280, [0.5, 0.5], cor='#C9C9C9', anim='escala', vazado=True, tremer=4),
    tx(47.30, corte(57), 'e as flores em', 'PinyonScript-Regular.ttf', 150, [0.5, 0.355], anim='subir', contorno=1,
       cor_contorno='#3A2414'),
    # "tons de MARROM": motion (camada 'marrom')
    tx(50.40, corte(59), 'me sinto perdendo', 'Archivo-Italic[wdth,wght].ttf', 86, [0.5, 0.68], anim='deslizar', peso=800, largura=100),
    tx(51.42, corte(61), 'O MEU CHÃO', MARKER, 140, [0.5, 0.77], cor=AMARELO, tremer=7),
    # refrão
    tx(54.56, corte(64), 'e o que eu vi', IS, 110, [0.5, 0.3], anim='subir'),
    tx(55.10, palavra(55.70), 'no teu', IS, 110, [0.5, 0.42]),
    tx(55.70, corte(65), 'OLHO', ANTON, 320, [0.5, 0.56], anim='escala'),
    tx(56.82, palavra(57.98), 'TANTO FEZ', PESADA, 120, [0.5, 0.17], cor=AMARELO, tremer=5),
    tx(57.98, corte(67), 'TANTO FAZ', PESADA, 120, [0.5, 0.5], cor=AMARELO, tremer=5),
    tx(58.82, corte(68), 'nós dois', IS, 190, [0.5, 0.5], anim='escala'),
    tx(59.78, corte(69) + 0.3, 'B.O.', GLITCH, 330, [0.5, 0.48], cor='#FF4D4D', anim='corte'),
    tx(60.40, corte(71), 'deixa pra depois', VHS, 118, [0.5, 0.74], anim='letra'),
    tx(62.06, corte(73), 'pra depois...', IS, 130, [0.5, 0.62], anim='subir', saida='sumir'),
    tx(67.62, palavra(68.36), 'eu não quero', IS, 110, [0.5, 0.32], anim='subir'),
    tx(68.36, corte(79), 'VOLTAR ATRÁS', ANTON, 165, [0.5, 0.44], anim='deslizar', de='direita'),
    tx(69.76, palavra(71.04), 'tudo que falou', IS, 110, [0.5, 0.34], anim='subir'),
    tx(71.04, corte(83), 'NÃO VALE MAIS', ANTON, 150, [0.5, 0.72], cor=AMARELO, anim='escala'),
    # "nada, mais nada" (neon) e a assinatura do fecho: motion (camadas 'neon' e 'assinatura')
    dict(t=corte(78), d=round(corte(79) - corte(78), 3), texto='<< REW', fonte=VHS, tam=104, cor='#F2F2EE',
         pos=[0.22, 0.14], anim='piscar', sombra=True),
]

# ---------------------------------------------------------------- motion (v4, HyperFrames)
# Cada bloco é uma composição em motion-src/compositions/<bloco>.html (gerada pelo motion.py com
# estes tempos, relativos ao início do bloco) e entra como camada com transparência.
_por_favor = [(64.62, 'por'), (64.96, 'favor'), (65.40, 'não'), (65.86, 'me'), (66.14, 'liga'), (66.64, 'mais')]
MOTION = {
    'marrom': dict(t=palavra(48.58), fim=corte(57), marcas={'tons': palavra(48.58), 'de': palavra(48.68),
                                                            'marrom': palavra(48.86)}),
    # a conversa: digita no tempo do canto, envia no fim do "mais"
    'mensagem': dict(t=round(palavra(64.62) - 0.3, 3), fim=round(corte(78) + 0.25, 3),
                     marcas={**{f'p{i}': palavra(m) for i, (m, _) in enumerate(_por_favor)}, 'envia': round(palavra(66.64) + 0.42, 3)},
                     palavras=[w for _, w in _por_favor]),
    'neon': dict(t=palavra(72.32), fim=corte(86), marcas={'nada1': palavra(72.32), 'apaga1': round(palavra(73.56) - 0.08, 3),
                                                          'mais': palavra(73.56), 'nada2': palavra(73.90)}),
    'assinatura': dict(t=corte(86), fim=DUR, marcas={'nome': corte(86), 'local': corte(86.5)}),
}
for b in MOTION.values():  # tempos relativos ao início do bloco
    b['d'] = round(b['fim'] - b['t'], 3)
    b['marcas'] = {k: round(v - b['t'], 3) for k, v in b['marcas'].items()}
CAMADAS = [dict(fonte=f'05-trabalho/2026-11-03-show-rnb/motion/{nome}.mov', t=b['t'], d=b['d'], ini=0)
           for nome, b in MOTION.items()]
(AQUI / 'motion-tempos.json').write_text(json.dumps(dict(fps=FPS, blocos=MOTION), ensure_ascii=False, indent=1),
                                        encoding='utf-8')


def pulso(k, forca, d=0.22):
    return dict(tipo='pulso', t=corte(k), d=d, forca=forca)


EFEITOS = [
    dict(tipo='flash', t=0.0, d=0.18, forca=0.75),
    *[pulso(k, 0.035) for k in (41, 45, 49, 53, 57)],
    dict(tipo='duotone', t=corte(45), d=round(corte(47) - corte(45), 3), sombra='#04101C', luz='#A8DCFF', forca=0.85,
         forma='cheio'),
    dict(tipo='glitch', t=palavra(44.02), d=0.27, forca=0.9),
    dict(tipo='brilho', t=corte(55), d=0.6, forca=0.4),
    dict(tipo='vazamento', t=corte(55), d=2.2, forca=0.35, ataque=0.3, forma='sino'),
    dict(tipo='tremor', t=palavra(51.42), d=0.45, forca=12),
    dict(tipo='strobe', t=corte(60), d=round(corte(61) - corte(60), 3), periodo=Q / 8, forca=0.55, forma='cheio'),
    # refrão: pulso em toda semínima (mais forte no tempo 1)
    *[pulso(k, 0.06 if k % 4 == 1 else 0.03) for k in range(61, 85)],
    dict(tipo='flash', t=corte(61), d=0.25, forca=0.7),
    dict(tipo='borrao', t=corte(61), d=0.3, forca=0.18),
    dict(tipo='aberracao', t=corte(61), d=0.35, forca=14),
    dict(tipo='tremor', t=corte(61), d=0.4, forca=14),
    dict(tipo='flash', t=corte(65), d=0.15, forca=0.35),
    dict(tipo='glitch', t=palavra(59.78), d=0.23, forca=0.8),
    dict(tipo='inverter', t=palavra(59.78), d=0.066, forma='cheio'),
    dict(tipo='aberracao', t=corte(68), d=0.3, forca=12),
    dict(tipo='flash', t=corte(73), d=0.15, forca=0.4),
    dict(tipo='borrao', t=corte(83), d=0.25, forca=0.12),
    dict(tipo='flash', t=corte(85), d=0.2, forca=0.8),
    dict(tipo='vazamento', t=corte(85), d=round(DUR - corte(85), 3), forca=0.28, ataque=0.6, forma='cheio', vel=0.4),
    dict(tipo='escurecer', t=round(DUR - 1.2, 3), d=1.2, ataque=1.2, forma='cheio'),
]

# ---------------------------------------------------------------- áudio
X = 0.06  # cruzamento entre trechos (seno² + cosseno² = volume constante)


def estudio(m0, m1, ganho, entrada=X, saida_=X):
    a, b = m0 - X / 2, m1 + X / 2
    return dict(arquivo='musica.mp3', ini=round(a, 4), fim=round(b, 4), t=round(saida(a), 4), entrada=entrada,
                saida=saida_, ganho=ganho)


def ao_vivo(take, m0, m1, ganho, saida_=X):
    a = m0 - X / 2
    return dict(clipe=VIVO, ini=vivo(take, a), d=round(m1 - m0 + X, 4), t=round(saida(a), 4), ganho=ganho, entrada=X,
                saida=saida_)


AUDIO = dict(
    lufs=-14,
    faixas=[
        dict(arquivo='musica.mp3', ini=INI, fim=round(q(61) + X / 2, 4), t=0.0, entrada=0.04, saida=X),
        estudio(q(61), q(73), -9),
        estudio(q(73), q(77), -15),     # o público canta
        estudio(q(77), q(85), -9),
        estudio(q(85), FIM_M, -3, saida_=2.8),
    ],
    ao_vivo=[
        # refrão 2 ao vivo, realinhado a cada compasso (ao vivo escorrega ~2 ms por semínima)
        ao_vivo('T2', q(61), q(65), 2.4),
        ao_vivo('T2', q(65), q(69), 2.4),
        ao_vivo('T2', q(69), q(73), 2.4),
        ao_vivo('T2', q(73), q(77), 4.0),
        ao_vivo('T2', q(77), q(81), 2.4),
        # "tudo que falou não vale mais, nada, mais, nada": a voz dele no fim do refrão 1
        ao_vivo('T1', q(81), q(85), 4.1),
        ao_vivo('T1', q(85), FIM_M - 0.4, 3.0, saida_=2.2),
        dict(clipe='IMG_2780.MP4', ini=2.9, d=round(DUR - saida(75.0) + 0.1, 3), t=round(saida(75.0), 3), ganho=6,
             entrada=0.8, saida=1.0),
    ],
    sfx=[
        dict(tipo='obturador', t=0.0, d=0.15, ganho=-6),
        dict(tipo='whoosh', t=round(corte(49) - 0.15, 3), d=0.35, ganho=-14),
        dict(tipo='glitch', t=palavra(44.02), d=0.25, ganho=-17),
        dict(tipo='reverso', t=corte(55), d=0.9, ganho=-15, termina_em=True),
        dict(tipo='riser', t=corte(61), d=round(3 * Q, 3), ganho=-11, termina_em=True),
        dict(tipo='impacto', t=corte(61), d=1.6, ganho=-8),
        dict(tipo='glitch', t=palavra(59.78), d=0.2, ganho=-17),
        dict(tipo='reverso', t=corte(79), d=0.8, ganho=-16, termina_em=True),
        dict(tipo='obturador', t=corte(85), d=0.15, ganho=-8),
    ],
)

LOOK = dict(contraste=1.15, pretos=10, teto=246, quente=0.55, sombras_frias=0.35, saturacao=0.95, halation=0.45,
            grao=0.035, grao_tam=1.7, vinheta=0.38)

plano = dict(nome='2026-11-03-show-rnb', brutos='01-brutos/2026-11-03-show-rnb', saida='06-saida/2026-11-03-show-rnb/final.mp4',
             w=1080, h=1920, fps=FPS, dur=DUR, look=LOOK, planos=planos(), textos=TEXTOS, camadas=CAMADAS, efeitos=EFEITOS,
             audio=AUDIO)
(AQUI / 'plano.json').write_text(json.dumps(plano, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'dur {DUR}s, {len(plano["planos"])} planos, {len(TEXTOS)} textos, {len(EFEITOS)} efeitos')
for p in plano['planos']:
    print(f"  {p['t']:6.3f} +{p['d']:5.3f}  {p.get('fonte', 'grade')} @{p.get('ini', '')}")
