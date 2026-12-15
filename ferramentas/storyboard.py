"""Storyboard pra aprovar ANTES do render final.

Uso:
    python storyboard.py <plano.json> [--saida storyboard.png]

Uma linha por cena: número, nome, tempo e layout; os quadros de verdade (cor,
texto e efeito aplicados pelo mesmo código do render, no meio de cada plano);
o que aparece escrito na tela; e o que acontece (entrada, efeitos, som). O
render final leva ~15 min, o storyboard ~1 min: ajuste ("deixa o título maior",
"troca esse take") se faz aqui, por texto, antes de gastar render.

Cena = campo `cena` dos planos: planos seguidos com a mesma cena viram uma linha
com vários quadros. Sem `cena`, cada plano é uma linha. `nota` no plano entra
como observação da cena.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from renderizar import FONTES, RAIZ, Montagem

L = 1080           # largura da imagem
M = 36             # margem
TW, TH = 150, 266  # miniatura 9:16
FUNDO, CARTAO, BRANCO, CINZA, LARANJA = (12, 12, 14), (24, 24, 28), (238, 236, 232), (140, 140, 148), (227, 120, 70)


def fonte(nome, tam):
    return ImageFont.truetype(str(FONTES / nome), tam)


SANS, SANS_B = fonte('Oswald[wght].ttf', 26), fonte('Oswald[wght].ttf', 30)
SERIFA, TITULO = fonte('InstrumentSerif-Italic.ttf', 34), fonte('InstrumentSerif-Italic.ttf', 84)
for f, p in ((SANS, 400), (SANS_B, 600)):
    try:
        f.set_variation_by_axes([p])
    except Exception:
        pass


def quebrar(d, texto, f, largura):
    linhas, atual = [], ''
    for p in texto.split():
        teste = (atual + ' ' + p).strip()
        if d.textlength(teste, font=f) <= largura:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    return linhas + ([atual] if atual else [])


NOMES = {'aberracao': 'aberração', 'borrao': 'borrão radial', 'pulso': 'pulso de zoom', 'pb': 'P&B',
         'vazamento': 'vazamento de luz', 'inverter': 'inversão', 'escurecer': 'escurece'}


def mmss(t):
    return f'{int(t // 60)}:{t % 60:04.1f}'


def descrever(p):
    """Layout do plano em poucas palavras."""
    if p.get('tipo') == 'grade':
        partes = [f"tela dividida {p.get('layout', '2x2')}"]
    elif Path(p.get('fonte', '')).suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
        partes = [f"foto {p.get('modo', 'cheio')}"]
    else:
        partes = [f"{Path(p.get('fonte', '')).stem} @{p.get('ini', 0):.1f}s"]
    for chave, nome in (('moldura', 'filmadora'), ('sobrepor', 'dupla exposição'), ('stutter', 'stutter'),
                        ('reverso', 'de trás pra frente'), ('pb', 'P&B')):
        if p.get(chave):
            partes.append(nome)
    if p.get('espelho'):
        partes.append('espelho' if p['espelho'] == 'h' else 'caleidoscópio')
    if isinstance(p.get('vel'), list):
        partes.append('rampa de velocidade')
    if p.get('entrada'):
        partes.append(f"entra em {p['entrada']}")
    if isinstance(p.get('foco', [0])[0], list):
        partes.append('câmera andando')
    if isinstance(p.get('zoom'), list) and abs(p['zoom'][1] - p['zoom'][0]) > 0.04:
        partes.append('zoom ' + ('in' if p['zoom'][1] > p['zoom'][0] else 'out'))
    return ', '.join(partes)


def cenas(plano):
    grupos = []
    for i, p in enumerate(sorted(plano['planos'], key=lambda x: x['t'])):
        nome = p.get('cena') or f'plano {i + 1}'
        if grupos and p.get('cena') and grupos[-1]['nome'] == nome:
            grupos[-1]['planos'].append(p)
        else:
            grupos.append({'nome': nome, 'planos': [p]})
    for g in grupos:
        g['t0'] = g['planos'][0]['t']
        g['t1'] = g['planos'][-1]['t'] + g['planos'][-1]['d']
    return grupos


def no_trecho(itens, t0, t1, campo='t'):
    return [x for x in itens if t0 <= x[campo] < t1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('plano')
    ap.add_argument('--saida')
    a = ap.parse_args()
    caminho = Path(a.plano)
    plano = json.loads(caminho.read_text(encoding='utf-8'))
    saida = Path(a.saida) if a.saida else caminho.with_name('storyboard.png')
    mont = Montagem(plano, 0.5)
    fps = mont.ctx.fps
    grupos = cenas(plano)
    audio = plano.get('audio', {})
    tmp = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    cartoes = []
    for k, g in enumerate(grupos, 1):
        quadros = []
        for p in g['planos'][:6]:
            n = int(round((p['t'] + p['d'] / 2) * fps))
            F = cv2.cvtColor(mont.quadro(n), cv2.COLOR_BGR2RGB)
            quadros.append(Image.fromarray(F).resize((TW, TH), Image.LANCZOS))
        textos = []
        for x in sorted(no_trecho(plano.get('textos', []), g['t0'], g['t1']), key=lambda x: x['t']):
            if x['texto'] not in textos:
                textos.append(x['texto'])
        # mensagem que se escreve palavra a palavra: fica só a frase completa
        textos = [s for s in textos if not any(o != s and o.startswith(s) for o in textos)]
        acontece = [descrever(p) for p in g['planos']]
        efs = sorted({NOMES.get(e['tipo'], e['tipo']) for e in no_trecho(plano.get('efeitos', []), g['t0'], g['t1'])})
        if efs:
            acontece.append('efeitos: ' + ', '.join(efs))
        sons = sorted({s.get('nome') or s.get('tipo') or Path(s['arquivo']).stem
                       for s in no_trecho(audio.get('sfx', []), g['t0'], g['t1'])})
        if sons:
            acontece.append('som: ' + ', '.join(sons))
        vivos = no_trecho(audio.get('ao_vivo', []), g['t0'] - 0.1, g['t1'])
        if vivos:
            acontece.append('áudio ao vivo: ' + ', '.join(sorted({Path(v['clipe']).stem for v in vivos})))
        notas = list(dict.fromkeys(p['nota'] for p in g['planos'] if p.get('nota')))
        corpo = []  # (fonte, cor, linha)
        for s in textos:
            corpo += [(SERIFA, BRANCO, ln) for ln in quebrar(tmp, f'"{s}"', SERIFA, L - 2 * M - 40)]
        for s in notas + acontece:
            corpo += [(SANS, CINZA, ln) for ln in quebrar(tmp, s, SANS, L - 2 * M - 40)]
        altura = 20 + 46 + 14 + TH + 18 + sum(42 if f is SERIFA else 34 for f, _, _ in corpo) + 20
        cartoes.append((k, g, quadros, corpo, altura))

    total = 40 + 110 + 50 + sum(c[4] + 18 for c in cartoes) + 30
    img = Image.new('RGB', (L, total), FUNDO)
    d = ImageDraw.Draw(img)
    d.text((M, 40), 'Story', font=fonte('Anton-Regular.ttf', 84), fill=BRANCO)
    d.text((M + d.textlength('Story', font=fonte('Anton-Regular.ttf', 84)) + 6, 44), 'board', font=TITULO, fill=BRANCO)
    d.text((M, 150), f"{len(grupos)} cenas · {plano['dur']:.1f} s · aprovar antes do render", font=SANS, fill=CINZA)
    y = 200
    limites = []  # onde cada cartão termina (corte de página fica entre cenas)
    for k, g, quadros, corpo, altura in cartoes:
        d.rounded_rectangle([M, y, L - M, y + altura], radius=22, fill=CARTAO)
        x0, yy = M + 20, y + 20
        d.ellipse([x0, yy, x0 + 40, yy + 40], fill=LARANJA)
        d.text((x0 + 20, yy + 20), str(k), font=SANS_B, fill=BRANCO, anchor='mm')
        d.text((x0 + 56, yy + 2), g['nome'], font=SANS_B, fill=BRANCO)
        d.text((x0 + 56 + d.textlength(g['nome'], font=SANS_B) + 16, yy + 6),
               f"{mmss(g['t0'])} a {mmss(g['t1'])} · {len(g['planos'])} plano{'s' if len(g['planos']) > 1 else ''}",
               font=SANS, fill=CINZA)
        yy += 60
        for i, q in enumerate(quadros):
            img.paste(q, (x0 + i * (TW + 12), yy))
        if len(g['planos']) > len(quadros):
            d.text((x0 + len(quadros) * (TW + 12), yy + TH // 2), f"+{len(g['planos']) - len(quadros)}", font=SANS_B, fill=CINZA)
        yy += TH + 18
        for f, cor, ln in corpo:
            d.text((x0, yy), ln, font=f, fill=cor)
            yy += 42 if f is SERIFA else 34
        y += altura + 18
        limites.append(y)
    # páginas de até ~7600 px: o envio pro celular recusa imagem com mais de 8000 px
    paginas, ini = [], 0
    for i, fim in enumerate(limites):
        prox = limites[i + 1] if i + 1 < len(limites) else None
        if prox is None or prox - ini > 7600:
            paginas.append((ini, total if prox is None else fim))
            ini = fim
    for f in saida.parent.glob(saida.stem + '-*' + saida.suffix):
        f.unlink()
    if len(paginas) == 1:
        img.save(saida, optimize=True)
        print(f'{saida}  ({len(grupos)} cenas, {img.size[0]}x{img.size[1]})')
        return
    for i, (a, b) in enumerate(paginas, 1):
        pg = Image.new('RGB', (L, b - a + (0 if i == 1 else 40)), FUNDO)
        pg.paste(img.crop((0, a, L, b)), (0, 0 if i == 1 else 40))
        destino = saida.with_name(f'{saida.stem}-{i}{saida.suffix}')
        pg.save(destino, optimize=True)
        print(f'{destino}  (página {i}/{len(paginas)}, {pg.size[1]} px)')


if __name__ == '__main__':
    main()
