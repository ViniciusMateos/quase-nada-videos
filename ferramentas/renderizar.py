"""Renderiza o vídeo final a partir de um plano de edição (JSON).

Uso:
    python renderizar.py <plano.json> [--previa] [--de S] [--ate S]

O plano diz, em segundos da saída, qual trecho de qual bruto entra (zoom,
câmera andando, velocidade, stutter, espelho/caleidoscópio, dupla exposição,
moldura de filmadora, grade 2x2 ou faixas, foto, transição de entrada), os
efeitos (flash, brilho, vazamento de luz, tremor, P&B, aberração, pulso de
zoom, borrão radial, glitch, strobe, inversão, duotone), as camadas de motion
com transparência (HyperFrames), os textos e o áudio
(trechos da música, áudio ao vivo dos clipes e efeitos sonoros gerados aqui).
Sai o mp4 pronto (H.264 + AAC a -14 LUFS) e a versão sem a música.

`--previa` renderiza em meia resolução e rápido, pra conferir antes do final.
`--de/--ate` renderiza só um pedaço (também em prévia), pra ajustar um trecho.
"""
import argparse
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import signal

from analisar_brutos import filtro_sdr, sondar

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / '04-assets' / 'fontes'
SR = 48000
FOTO_EXT = {'.jpg', '.jpeg', '.png', '.webp'}


# ---------------------------------------------------------------- utilidades

def suave(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def interp(par, u, curva='linear'):
    """Valor fixo ou [início, fim] ao longo do plano (u de 0 a 1)."""
    if not isinstance(par, (list, tuple)):
        return par
    u = min(max(u, 0.0), 1.0)
    if curva == 'suave':
        u = suave(u)
    elif curva == 'soco':  # chega rápido e assenta (punch-in)
        u = (1 - np.exp(-7 * u)) / (1 - np.exp(-7))
    return par[0] + (par[1] - par[0]) * u


def rgb(hexa):
    h = hexa.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def bgr(hexa):
    return rgb(hexa)[::-1]


def tela(a, b):
    """Mistura 'screen' de duas imagens uint8."""
    return 255 - cv2.multiply(255 - a, 255 - b, scale=1 / 255)


def enquadrar(q, W, H, zoom=1.0, foco=(0.5, 0.5), giro=0.0, desloc=(0, 0)):
    """Preenche WxH com a fonte (cover), com zoom, ponto de foco e giro (subpixel, sem tremer)."""
    sh, sw = q.shape[:2]
    esc = max(W / sw, H / sh) * zoom
    cw, ch = W / esc, H / esc
    cx = min(max(foco[0] * sw, cw / 2), sw - cw / 2)
    cy = min(max(foco[1] * sh, ch / 2), sh - ch / 2)
    a = np.deg2rad(giro)
    c, s = np.cos(a) * esc, np.sin(a) * esc
    M = np.float32([[c, -s, W / 2 + desloc[0] - (c * cx - s * cy)],
                    [s, c, H / 2 + desloc[1] - (s * cx + c * cy)]])
    return cv2.warpAffine(q, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT101)


def borrao_radial(F, esc0, esc1, n=5):
    """Média de cópias em escalas de esc0 a esc1 a partir do centro (zoom borrado)."""
    H, W = F.shape[:2]
    acum = np.zeros_like(F, np.float32)
    for s in np.linspace(esc0, esc1, n):
        M = np.float32([[s, 0, W / 2 * (1 - s)], [0, s, H / 2 * (1 - s)]])
        acum += cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
    return (acum / n).astype(np.uint8)


def glitch(F, forca, semente):
    """Fatias horizontais deslocadas + canais separados + um bloco com a cor trocada."""
    H, W = F.shape[:2]
    rng = np.random.default_rng(int(semente) * 7919 + 13)
    G = F.copy()
    for _ in range(int(5 + 9 * forca)):
        y = int(rng.uniform(0, H))
        h = int(rng.uniform(0.006, 0.05) * H)
        G[y:y + h] = np.roll(G[y:y + h], int(rng.uniform(-1, 1) * W * 0.12 * forca), axis=1)
    px = int(W * 0.018 * forca)
    if px:
        b, g, r = cv2.split(G)
        G = cv2.merge([np.roll(b, -px, axis=1), g, np.roll(r, px, axis=1)])
    if forca > 0.4:
        y, h = int(rng.uniform(0.1, 0.8) * H), int(rng.uniform(0.03, 0.09) * H)
        G[y:y + h] = G[y:y + h][..., ::-1]
    return G


# ---------------------------------------------------------------- fontes de imagem

class Fontes:
    def __init__(self, pasta):
        self.pasta = Path(pasta)
        self.meta = {}
        self.fotos = {}

    def caminho(self, nome):
        """Bruto pelo nome; caminho com pasta (ex.: clipe de motion em 05-trabalho/) vale a partir da raiz do projeto."""
        p = Path(nome)
        if p.is_absolute():
            return p
        if len(p.parts) > 1 and (RAIZ / p).exists():
            return RAIZ / p
        return self.pasta / p

    def info(self, nome):
        if nome not in self.meta:
            self.meta[nome] = sondar(self.caminho(nome))
        return self.meta[nome]

    def quadros(self, nome, ini, dur, fps):
        m = self.info(nome)
        w, h = m['width'], m['height']
        c = 4 if m.get('alfa') else 3  # com transparência vem BGRA
        p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, ini):.3f}', '-i', str(self.caminho(nome)),
                            '-t', f'{dur:.3f}', '-vf', f"{filtro_sdr(m)}fps={fps}", '-an',
                            '-f', 'rawvideo', '-pix_fmt', 'bgra' if c == 4 else 'bgr24', '-'], capture_output=True, check=True)
        n = len(p.stdout) // (w * h * c)
        if n == 0:
            raise RuntimeError(f'{nome} sem quadros em {ini:.2f}s')
        return np.frombuffer(p.stdout[:n * w * h * c], np.uint8).reshape(n, h, w, c)

    def foto(self, nome):
        if nome not in self.fotos:
            im = cv2.imread(str(self.caminho(nome)))
            if im is None:
                raise RuntimeError(f'não abriu a foto {nome}')
            self.fotos[nome] = im
        return self.fotos[nome]


def posicoes(n, vel, stutter, curva):
    """Índice (fracionário) do quadro da fonte para cada quadro de saída."""
    idx = np.arange(n, dtype=np.float64)
    if stutter:  # repete o 1º trecho k quadros 'vezes' vezes e segue
        k, vezes = stutter
        idx = np.where(idx < k * vezes, idx % k, idx - k * (vezes - 1))
    if isinstance(vel, (list, tuple)):  # rampa: posição acumulada quadro a quadro
        v = np.array([interp(vel, i / max(1, n - 1), curva) for i in range(n)])
        acum = np.concatenate([[0], np.cumsum(v[:-1])])
        return np.interp(idx, np.arange(n), acum)
    return idx * vel


def pegar(qs, pos):
    i0 = int(pos)
    f = pos - i0
    i0 = min(i0, len(qs) - 1)
    i1 = min(i0 + 1, len(qs) - 1)
    if f < 0.08 or i0 == i1:
        return qs[i0]
    return cv2.addWeighted(qs[i0], 1 - f, qs[i1], f, 0)


# ---------------------------------------------------------------- filmadora (tela dentro de tela)

class Filmadora:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.fonte = ImageFont.truetype(str(FONTES / 'VT323-Regular.ttf'), int(W * 0.062))
        self.fonte_p = ImageFont.truetype(str(FONTES / 'VT323-Regular.ttf'), int(W * 0.05))
        self.ww = int(W * 0.9)
        self.wh = int(self.ww * 3 / 4)
        self.linhas = {}

    def osd(self, jan, segundos, cfg):
        img = Image.fromarray(cv2.cvtColor(jan, cv2.COLOR_BGR2RGB))
        d = ImageDraw.Draw(img)
        ww, wh = img.size
        m = int(ww * 0.05)
        if cfg.get('cheia'):  # tela cheia: margem de área segura do Reels (topo e base livres)
            m = int(self.W * 0.07)
        branco, sombra = (240, 240, 235), (20, 20, 20)

        def txt(xy, s, f, anchor='la'):
            d.text((xy[0] + 3, xy[1] + 3), s, font=f, fill=sombra, anchor=anchor)
            d.text(xy, s, font=f, fill=branco, anchor=anchor)

        topo, base = m, wh - m
        if cfg.get('cheia'):
            topo, base = int(wh * 0.13), int(wh * 0.76)
        txt((m, topo), cfg.get('modo', 'PLAY'), self.fonte)
        tw = d.textlength(cfg.get('modo', 'PLAY'), font=self.fonte)
        x0, y0, s = m + tw + int(ww * 0.025), topo + int(self.fonte.size * 0.22), int(self.fonte.size * 0.6)
        d.polygon([(x0 + 3, y0 + 3), (x0 + 3, y0 + s + 3), (x0 + s * 0.9 + 3, y0 + s / 2 + 3)], fill=sombra)
        d.polygon([(x0, y0), (x0, y0 + s), (x0 + s * 0.9, y0 + s / 2)], fill=branco)
        seg = int(cfg.get('contador_ini', 0) + segundos)
        txt((m, base), f"SP   {seg // 3600}:{seg // 60 % 60:02d}:{seg % 60:02d}", self.fonte_p, 'ld')
        if cfg.get('hora'):
            txt((ww - m, base - int(self.fonte_p.size * 1.05)), cfg['hora'], self.fonte_p, 'rd')
        if cfg.get('data'):
            txt((ww - m, base), cfg['data'], self.fonte_p, 'rd')
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

    def vhs(self, jan):
        jan = cv2.GaussianBlur(jan, (0, 0), 0.9)
        ycc = cv2.cvtColor(jan, cv2.COLOR_BGR2YCrCb)
        for c in (1, 2):  # cor vaza pro lado, como fita
            ycc[..., c] = np.roll(cv2.blur(ycc[..., c], (11, 1)), 4, axis=1)
        jan = cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR)
        h = jan.shape[0]
        if h not in self.linhas:  # linhas de varredura
            lin = np.ones((h, 1, 1), np.float32)
            lin[::max(2, int(self.W / 270))] = 0.84
            self.linhas[h] = lin
        return (jan.astype(np.float32) * self.linhas[h]).astype(np.uint8)

    def __call__(self, F, segundos, cfg):
        W, H = self.W, self.H
        if cfg.get('cheia'):  # a tela toda vira a fita
            return self.osd(self.vhs(F), segundos, cfg)
        fundo = cv2.resize(cv2.GaussianBlur(cv2.resize(F, (W // 10, H // 10)), (0, 0), 2.5), (W, H))
        fundo = (fundo * 0.32).astype(np.uint8)
        ch = int(W * 3 / 4)
        y0 = int((H - ch) * cfg.get('janela_y', 0.5))
        jan = cv2.resize(F[y0:y0 + ch], (self.ww, self.wh), interpolation=cv2.INTER_AREA)
        jan = self.osd(self.vhs(jan), segundos, cfg)
        x, y = (W - self.ww) // 2, int((H - self.wh) * cfg.get('posicao_y', 0.46))
        b = max(2, W // 360)
        cv2.rectangle(fundo, (x - b, y - b), (x + self.ww + b - 1, y + self.wh + b - 1), (200, 200, 195), -1)
        fundo[y:y + self.wh, x:x + self.ww] = jan
        return fundo


# ---------------------------------------------------------------- planos

class Plano:
    def __init__(self, p, ctx):
        self.p = p
        self.ctx = ctx
        self.n = max(1, int(round((p['t'] + p['d']) * ctx.fps)) - int(round(p['t'] * ctx.fps)))
        self.tipo = p.get('tipo') or ('foto' if Path(p.get('fonte', '')).suffix.lower() in FOTO_EXT else 'video')
        self.qs = None
        self.celulas = None
        self.qs2 = None

    def preparar(self):
        p, ctx = self.p, self.ctx
        if self.tipo == 'video':
            st = p.get('stutter')
            stq = (max(1, int(round(st['trecho'] * ctx.fps))), st['vezes']) if st else None
            self.pos = posicoes(self.n, p.get('vel', 1.0), stq, p.get('curva_vel', 'suave'))
            dur = (self.pos.max() + 2) / ctx.fps
            self.qs = ctx.fontes.quadros(p['fonte'], p.get('ini', 0), dur, ctx.fps)
            if p.get('reverso'):  # toca o trecho de trás pra frente (termina em 'ini')
                self.qs = self.qs[::-1]
        elif self.tipo == 'grade':
            self.celulas = []
            for c in p['celulas']:
                qs = ctx.fontes.quadros(c['fonte'], c.get('ini', 0), self.p['d'] + 0.2, ctx.fps)
                self.celulas.append((c, qs))
        if p.get('sobrepor'):  # dupla exposição: outro clipe por cima
            s = p['sobrepor']
            self.qs2 = ctx.fontes.quadros(s['fonte'], s.get('ini', 0), self.p['d'] * s.get('vel', 1.0) + 0.2, ctx.fps)

    def liberar(self):
        self.qs = None
        self.celulas = None
        self.qs2 = None

    def quadro(self, j):
        p, ctx = self.p, self.ctx
        W, H = ctx.W, ctx.H
        u = j / max(1, self.n - 1)
        curva = p.get('curva', 'linear')
        zoom = interp(p.get('zoom', 1.0), u, curva)
        foco = p.get('foco', [0.5, 0.5])
        if isinstance(foco[0], (list, tuple)):  # câmera andando dentro do quadro: [[x0,y0],[x1,y1]]
            foco = [interp([foco[0][0], foco[1][0]], u, curva), interp([foco[0][1], foco[1][1]], u, curva)]
        giro = interp(p.get('giro', 0.0), u, curva)
        if self.tipo == 'video':
            F = enquadrar(pegar(self.qs, self.pos[j]), W, H, zoom, foco, giro)
            if F.shape[2] == 4:  # motion com transparência como plano: sobre preto
                F = (F[..., :3].astype(np.float32) * (F[..., 3:] / 255.0)).astype(np.uint8)
        elif self.tipo == 'foto':
            F = self.foto(j, u, zoom, foco, giro)
        else:
            F = self.grade(j)
        if p.get('desfocar'):  # fundo embaçado (ex.: atrás da tela de chamada); [a, b] anda ao longo do plano
            sig = interp(p['desfocar'], u, curva) * W / 1080
            if sig > 0.3:
                F = cv2.GaussianBlur(F, (0, 0), sig)
        if p.get('espelho') == 'h':  # vira "outro ângulo"
            F = cv2.flip(F, 1)
        elif p.get('espelho') == 'caleido':  # metade esquerda espelhada na direita
            F = F.copy()
            F[:, W // 2:] = cv2.flip(F[:, :W - W // 2], 1)
        if p.get('sobrepor'):
            F = self.sobrepor(F, j, u)
        if p.get('entrada') and j < 8:
            F = self.entrada(F, j, p['entrada'])
        if p.get('moldura') == 'filmadora':
            F = ctx.filmadora(F, j / ctx.fps, p.get('osd', {}))
        return F

    def sobrepor(self, F, j, u):
        s, W, H = self.p['sobrepor'], self.ctx.W, self.ctx.H
        q = self.qs2[min(int(j * s.get('vel', 1.0)), len(self.qs2) - 1)]
        G = enquadrar(q, W, H, interp(s.get('zoom', 1.15), u), s.get('foco', [0.5, 0.45]), interp(s.get('giro', 0.0), u))
        if s.get('espelho'):
            G = cv2.flip(G, 1)
        a = interp(s.get('opacidade', 0.45), u)
        if G.shape[2] == 4:  # motion com transparência (HyperFrames): entra só o desenho
            al = G[..., 3:].astype(np.float32) / 255.0 * a
            return (F.astype(np.float32) * (1 - al) + G[..., :3].astype(np.float32) * al).astype(np.uint8)
        if s.get('modo', 'tela') == 'tela':  # luz soma luz: palco por cima do rosto
            return cv2.addWeighted(F, 1 - a, tela(F, G), a, 0)
        return cv2.addWeighted(F, 1 - a, G, a, 0)

    def entrada(self, F, j, tipo):
        W, H = self.ctx.W, self.ctx.H
        if tipo == 'desfoque' and j < 7:
            return cv2.GaussianBlur(F, (0, 0), (7 - j) * W / 360)
        if tipo in ('chicote', 'chicote_v') and j < 5:
            k = (5 - j) / 5
            if tipo == 'chicote':
                M = np.float32([[1, 0, -int(W * 0.35 * k * k)], [0, 1, 0]])
                borr = (max(1, int(W * 0.12 * k)), 1)
            else:
                M = np.float32([[1, 0, 0], [0, 1, -int(H * 0.3 * k * k)]])
                borr = (1, max(1, int(H * 0.1 * k)))
            F = cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
            return cv2.blur(F, borr)
        if tipo == 'zoom' and j < 6:  # entra de longe com borrão radial
            k = ((6 - j) / 6) ** 2
            return borrao_radial(F, 1 + 0.5 * k, 1 + 0.5 * k + 0.12 * k)
        if tipo == 'giro' and j < 6:  # gira entrando
            k = ((6 - j) / 6) ** 2
            acum = np.zeros_like(F, np.float32)
            for a in np.linspace(28 * k, 20 * k, 4):
                M = cv2.getRotationMatrix2D((W / 2, H / 2), a, 1 + 0.25 * k)
                acum += cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
            return (acum / 4).astype(np.uint8)
        if tipo == 'glitch' and j < 4:
            return glitch(F, 0.9 - j * 0.2, j)
        return F

    def foto(self, j, u, zoom, foco, giro):
        p, ctx = self.p, self.ctx
        W, H = ctx.W, ctx.H
        img = ctx.fontes.foto(p['fonte']).copy()
        marca = p.get('marca')
        if marca:  # marca-texto (multiplica a cor sobre o papel)
            t = j / ctx.fps
            prog = suave((t - marca.get('t0', 0)) / max(0.01, marca.get('d', 0.4)))
            if prog > 0:
                x0, y0, x1, y1 = marca['caixa']
                xe = int(x0 + (x1 - x0) * prog)
                roi = img[y0:y1, x0:xe].astype(np.float32)
                cor = np.array(bgr(marca.get('cor', '#FFE14D')), np.float32) / 255
                img[y0:y1, x0:xe] = (roi * (0.15 + 0.85 * cor)).astype(np.uint8)
        if p.get('modo', 'cheio') == 'cheio':
            return enquadrar(img, W, H, zoom, foco, giro)
        # polaroide sobre fundo desfocado
        fundo = enquadrar(cv2.resize(img, (img.shape[1] // 3 or 1, img.shape[0] // 3 or 1)), W // 6, H // 6)
        fundo = cv2.resize(cv2.GaussianBlur(fundo, (0, 0), 3), (W, H))
        fundo = (fundo * 0.38).astype(np.uint8)
        lw = int(W * p.get('largura', 0.8))
        lh = int(img.shape[0] * lw / img.shape[1])
        if lh > H * 0.78:
            lh = int(H * 0.78)
            lw = int(img.shape[1] * lh / img.shape[0])
        ft = cv2.resize(img, (lw, lh), interpolation=cv2.INTER_CUBIC)
        b = int(W * 0.022)
        ft = cv2.copyMakeBorder(ft, b, int(b * 3.2), b, b, cv2.BORDER_CONSTANT, value=(236, 240, 242))
        fh, fw = ft.shape[:2]
        a = np.deg2rad(giro)
        c, s = np.cos(a), np.sin(a)
        cx, cy = W * foco[0], H * foco[1]
        M = np.float32([[c, -s, cx - (c * fw / 2 - s * fh / 2)], [s, c, cy - (s * fw / 2 + c * fh / 2)]])
        masc = cv2.warpAffine(np.full((fh, fw), 255, np.uint8), M, (W, H))
        somb = cv2.GaussianBlur(masc, (0, 0), W * 0.02)
        somb = np.roll(somb, int(W * 0.015), axis=0)
        fundo = (fundo * (1 - somb[..., None] / 255 * 0.7)).astype(np.uint8)
        cola = cv2.warpAffine(ft, M, (W, H), flags=cv2.INTER_CUBIC)
        m3 = masc[..., None].astype(np.float32) / 255
        comp = (fundo * (1 - m3) + cola * m3).astype(np.uint8)
        return enquadrar(comp, W, H, zoom, (0.5, 0.5)) if zoom != 1 else comp

    def grade(self, j):
        ctx = self.ctx
        W, H = ctx.W, ctx.H
        gap = max(4, W // 135)
        lay = self.p.get('layout', '2x2')  # '2x2' | '3h' (3 faixas) | '2h' (2 faixas)
        if lay == '2x2':
            cw, chh = (W - gap) // 2, (H - gap) // 2
            caixas = [((k % 2) * (cw + gap), (k // 2) * (chh + gap), cw, chh) for k in range(4)]
        else:
            nf = int(lay[0])
            chh = (H - gap * (nf - 1)) // nf
            caixas = [(0, k * (chh + gap), W, chh) for k in range(nf)]
        F = np.zeros((H, W, 3), np.uint8)
        t = j / ctx.fps
        for k, (c, qs) in enumerate(self.celulas):
            if t < c.get('entra', 0):
                continue
            dj = int((t - c.get('entra', 0)) * ctx.fps)
            q = qs[min(dj + int(c.get('entra', 0) * ctx.fps), len(qs) - 1)]
            x, y, cw, chh = caixas[k]
            cel = enquadrar(q, cw, chh, c.get('zoom', 1.0), c.get('foco', [0.5, 0.45]))
            if c.get('pb'):
                cel = cv2.cvtColor(cv2.cvtColor(cel, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            if c.get('espelho'):
                cel = cv2.flip(cel, 1)
            if dj < 2:  # cada célula entra com um flash
                cel = cv2.convertScaleAbs(cel, alpha=0.5, beta=127)
            F[y:y + chh, x:x + cw] = cel
        return F


# ---------------------------------------------------------------- look (cor de filme)

class Look:
    def __init__(self, cfg, W, H):
        self.cfg = cfg
        self.W, self.H = W, H
        x = np.arange(256) / 255
        k = cfg.get('contraste', 1.0)
        s_curva = 0.5 + 0.5 * np.tanh((x - 0.5) * 3) / np.tanh(1.5)
        base = x + (k - 1) * (s_curva - x)
        pretos, teto = cfg.get('pretos', 0) / 255, cfg.get('teto', 255) / 255
        base = pretos + (teto - pretos) * np.clip(base, 0, 1)
        q, fria = cfg.get('quente', 0.0), cfg.get('sombras_frias', 0.0)
        meio = base * (1 - base) * 4
        r = base + q * (0.06 * meio + 0.02 * base)
        g = base + q * 0.015 * meio
        b = base - q * (0.07 * meio + 0.02 * base) + fria * 0.06 * (1 - base) ** 2
        self.lut = np.clip(np.stack([b, g, r], -1) * 255, 0, 255).astype(np.uint8).reshape(1, 256, 3)
        rng = np.random.default_rng(7)
        gs = cfg.get('grao', 0.0) * 255
        tam = cfg.get('grao_tam', 1.6)
        self.grao = []
        if gs > 0:
            for _ in range(6):
                n = rng.standard_normal((int(H / tam), int(W / tam))).astype(np.float32)
                self.grao.append(cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC)[..., None] * gs)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
        self.vinheta = (1 - cfg.get('vinheta', 0.0) * np.clip(d - 0.25, 0, 1) ** 1.6 / 0.75 ** 1.6)[..., None]
        self.i = 0

    def cor(self, F):
        F = cv2.LUT(F, self.lut)
        sat = self.cfg.get('saturacao', 1.0)
        if abs(sat - 1) > 1e-3:
            cinza = cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            F = cv2.addWeighted(F, sat, cinza, 1 - sat, 0)
        hal = self.cfg.get('halation', 0.0)
        if hal > 0:
            W, H = self.W, self.H
            pq = cv2.resize(F, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            lum = cv2.cvtColor(pq, cv2.COLOR_BGR2GRAY).astype(np.float32)
            m = np.clip((lum - 170) / 85, 0, 1)[..., None]
            brilho = cv2.GaussianBlur(pq.astype(np.float32) * m, (0, 0), W / 4 * 0.025)
            brilho = brilho * np.array([0.3, 0.5, 1.0], np.float32) * hal
            F = cv2.add(F, cv2.resize(np.clip(brilho, 0, 255).astype(np.uint8), (W, H)))
        return F

    def acabamento(self, F):
        Ff = F.astype(np.float32) * self.vinheta
        if self.grao:
            self.i += 1
            Ff += self.grao[self.i % len(self.grao)]
        return np.clip(Ff, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- textos

class Texto:
    def __init__(self, e, esc):
        self.e = e
        self.esc = esc
        self.cache = {}

    def imagem(self, s):
        if s in self.cache:
            return self.cache[s]
        e, esc = self.e, self.esc
        fonte = ImageFont.truetype(str(FONTES / e['fonte']), max(8, int(e['tam'] * esc)))
        if e.get('peso'):
            try:
                fonte.set_variation_by_axes([e['peso']] + ([e['largura']] if e.get('largura') else []))
            except Exception:
                pass
        esp = int(fonte.size * e.get('entrelinha', 0.0))
        cont = int(e.get('contorno', 0) * esc)
        tmp = ImageDraw.Draw(Image.new('L', (1, 1)))
        x0, y0, x1, y1 = tmp.multiline_textbbox((0, 0), s or ' ', font=fonte, stroke_width=cont, align='center', spacing=esp)
        pad = int(fonte.size * e.get('margem', 0.3))
        w, h = int(np.ceil(x1 - x0)) + 2 * pad, int(np.ceil(y1 - y0)) + 2 * pad  # texto em várias linhas vem com medida quebrada
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        if e.get('caixa'):
            ImageDraw.Draw(img).rectangle([0, 0, w, h], fill=rgb(e['caixa']) + (255,))
        if e.get('sombra'):
            som = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(som).multiline_text((pad - x0, pad - y0 + int(fonte.size * 0.04)), s, font=fonte,
                                               fill=(0, 0, 0, 170), align='center', spacing=esp, stroke_width=cont)
            img = Image.alpha_composite(img, som.filter(ImageFilter.GaussianBlur(fonte.size * 0.08)))
        if e.get('brilho'):
            gl = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(gl).multiline_text((pad - x0, pad - y0), s, font=fonte, fill=rgb(e['brilho']) + (200,),
                                              align='center', spacing=esp, stroke_width=cont)
            img = Image.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(fonte.size * 0.12)))
        if e.get('vazado'):  # só o contorno (letra oca)
            ImageDraw.Draw(img).multiline_text((pad - x0, pad - y0), s, font=fonte, fill=(0, 0, 0, 0), align='center',
                                               spacing=esp, stroke_width=max(2, cont or int(fonte.size * 0.035)),
                                               stroke_fill=rgb(e.get('cor', '#FFFFFF')) + (255,))
        else:
            ImageDraw.Draw(img).multiline_text((pad - x0, pad - y0), s, font=fonte, fill=rgb(e.get('cor', '#FFFFFF')) + (255,),
                                               align='center', spacing=esp, stroke_width=cont,
                                               stroke_fill=rgb(e.get('cor_contorno', '#000000')) + (255,))
        if e.get('giro'):
            img = img.rotate(e['giro'], resample=Image.BICUBIC, expand=True)
        arr = np.array(img)
        arr = np.dstack([arr[..., 2], arr[..., 1], arr[..., 0], arr[..., 3]])
        self.cache[s] = arr
        return arr

    def aplicar(self, F, t, fps):
        e = self.e
        dt = t - e['t']
        if dt < 0 or dt >= e['d']:
            return F
        anim = e.get('anim', 'pop')
        s, alfa, esc, dx, dy = e['texto'], 1.0, 1.0, 0.0, 0.0
        q = dt * fps
        if anim == 'pop':
            esc = 1 + 0.22 * np.exp(-q / 1.6)
            alfa = min(1.0, (q + 1) / 2)
        elif anim == 'escala':  # chega de perto da câmera e assenta
            esc = 1 + 1.4 * np.exp(-q / 2.2)
            alfa = min(1.0, (q + 1) / 3)
        elif anim == 'subir':
            u = suave(q / 7)
            alfa, dy = u, (1 - u) * 60 * self.esc
        elif anim == 'deslizar':  # entra de lado (de: 'esquerda' | 'direita')
            u = 1 - (1 - min(1.0, q / 6)) ** 3
            dx = (1 - u) * F.shape[1] * 0.7 * (-1 if e.get('de', 'esquerda') == 'esquerda' else 1)
        elif anim in ('digitar', 'letra'):
            n = len(s)
            frac = e.get('digitar_frac', 0.5 if anim == 'digitar' else 0.3)
            s = s[:max(1, int(np.ceil(n * min(1.0, dt / max(0.05, e['d'] * frac)))))]
        elif anim == 'piscar':
            alfa = 1.0 if q > 4 or int(q) % 2 == 0 else 0.15
        if e.get('tremer'):  # treme o tempo todo (px em 1080)
            rng = np.random.default_rng(int(t * fps) * 31 + len(s))
            dx += rng.uniform(-1, 1) * e['tremer'] * self.esc
            dy += rng.uniform(-1, 1) * e['tremer'] * self.esc
        fim = e['d'] - dt
        if e.get('saida', 'corte') == 'sumir' and fim < 0.2:
            alfa *= fim / 0.2
        img = self.imagem(s)
        if abs(esc - 1) > 0.01:
            img = cv2.resize(img, (max(1, int(img.shape[1] * esc)), max(1, int(img.shape[0] * esc))), interpolation=cv2.INTER_LINEAR)
        H, W = F.shape[:2]
        cx, cy = e.get('pos', [0.5, 0.5])
        h, w = img.shape[:2]
        if anim in ('digitar', 'letra') and e.get('alinhar', 'centro') == 'esquerda':
            x = int(W * cx + dx)
        else:
            x = int(W * cx - w / 2 + dx)
        y = int(H * cy - h / 2 + dy)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return F
        sub = img[y0 - y:y1 - y, x0 - x:x1 - x]
        a = sub[..., 3:4].astype(np.float32) / 255 * alfa
        if e.get('janela') is not None:  # letra vazada: o vídeo só aparece por dentro das letras
            m = np.zeros((H, W, 1), np.float32)
            m[y0:y1, x0:x1] = a
            esc = float(e['janela']) * alfa  # quanto escurece fora das letras
            return (F.astype(np.float32) * (m + (1 - m) * (1 - esc))).astype(np.uint8)
        roi = F[y0:y1, x0:x1].astype(np.float32)
        F[y0:y1, x0:x1] = (roi * (1 - a) + sub[..., :3] * a).astype(np.uint8)
        return F


# ---------------------------------------------------------------- efeitos de tela

def envelope(e, t):
    """0..1 dentro do efeito: sobe em 'ataque' e cai até o fim."""
    dt = t - e['t']
    if dt < 0 or dt >= e['d']:
        return 0.0
    at = e.get('ataque', 0.0)
    if at and dt < at:
        return dt / at
    u = (dt - at) / max(1e-3, e['d'] - at)
    forma = e.get('forma', 'cai')
    if forma == 'cai':
        return (1 - u) ** 2
    if forma == 'sino':
        return np.sin(np.pi * u) ** 2
    return 1.0  # 'cheio'


class Efeitos:
    def __init__(self, lista, W, H):
        self.lista = lista
        self.W, self.H = W, H
        rng = np.random.default_rng(11)
        self.manchas = [(rng.uniform(0, 1), rng.uniform(0.1, 0.9), rng.uniform(0.25, 0.5), c)
                        for c in [(40, 110, 255), (60, 60, 235), (70, 170, 255)]]

    def ativos(self, t, tipos):
        for e in self.lista:
            if e['tipo'] in tipos:
                k = envelope(e, t)
                if k > 0:
                    yield e, k

    def pb(self, F, t):
        for e, _ in self.ativos(t, {'pb'}):
            return cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        return F

    def luz(self, F, t):
        W, H = self.W, self.H
        for e, k in self.ativos(t, {'vazamento'}):
            pw, ph = W // 8, H // 8
            camada = np.zeros((ph, pw, 3), np.float32)
            yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
            dt = t - e['t']
            for (x0, y0, r, cor) in self.manchas:
                cx = ((x0 + dt * 0.35 * e.get('vel', 1)) % 1.6 - 0.3) * pw
                g = np.exp(-(((xx - cx) / (r * pw)) ** 2 + ((yy - y0 * ph) / (r * ph * 1.6)) ** 2))
                camada += g[..., None] * np.array(cor, np.float32)
            camada = np.clip(camada * k * e.get('forca', 0.8), 0, 255).astype(np.uint8)
            F = tela(F, cv2.resize(camada, (W, H), interpolation=cv2.INTER_CUBIC))
        for e, k in self.ativos(t, {'brilho'}):
            pq = cv2.resize(F, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            bl = cv2.resize(cv2.GaussianBlur(pq, (0, 0), W / 4 * 0.03), (W, H))
            f = k * e.get('forca', 0.6)
            F = tela(F, cv2.convertScaleAbs(bl, alpha=f))
            F = cv2.convertScaleAbs(F, alpha=1 + 0.15 * f, beta=12 * f)
        return F

    def cor(self, F, t):
        """Duotone: luminância vira um degradê entre duas cores (sombra -> luz)."""
        for e, k in self.ativos(t, {'duotone'}):
            a, b = np.array(bgr(e.get('sombra', '#2A0A3A')), np.float32), np.array(bgr(e.get('luz', '#FFB347')), np.float32)
            lum = cv2.cvtColor(F, cv2.COLOR_BGR2GRAY).astype(np.float32)[..., None] / 255
            D = a + (b - a) * lum
            f = k * e.get('forca', 1.0)
            F = (F.astype(np.float32) * (1 - f) + D * f).astype(np.uint8)
        return F

    def finais(self, F, t):
        W, H = self.W, self.H
        for e, k in self.ativos(t, {'pulso'}):  # zoom de batida (a tela inteira, com texto)
            s = 1 + e.get('forca', 0.06) * k
            M = np.float32([[s, 0, W / 2 * (1 - s)], [0, s, H / 2 * (1 - s)]])
            F = cv2.warpAffine(F, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
        for e, k in self.ativos(t, {'borrao'}):  # zoom borrado radial
            F = borrao_radial(F, 1.0, 1 + e.get('forca', 0.12) * k)
        for e, k in self.ativos(t, {'glitch'}):
            F = glitch(F, e.get('forca', 0.8) * k, int(t * 30))
        for e, k in self.ativos(t, {'aberracao'}):
            px = int(e.get('forca', 10) * k * W / 1080)
            if px:
                b, g, r = cv2.split(F)
                F = cv2.merge([np.roll(b, -px, axis=1), g, np.roll(r, px, axis=1)])
        for e, k in self.ativos(t, {'tremor'}):
            a = e.get('forca', 14) * k * W / 1080
            fase = (t - e['t']) * 37
            M = np.float32([[1, 0, a * np.sin(fase * 1.7)], [0, 1, a * np.cos(fase * 2.3)]])
            F = cv2.warpAffine(F, M, (W, H), borderMode=cv2.BORDER_REFLECT101)
        for e, _ in self.ativos(t, {'strobe'}):  # pisca no período (ex.: semicolcheia)
            if int((t - e['t']) / e.get('periodo', 0.217)) % 2:
                F = cv2.convertScaleAbs(F, alpha=1 - e.get('forca', 0.7))
        for e, _ in self.ativos(t, {'inverter'}):
            F = 255 - F
        for e, k in self.ativos(t, {'flash'}):
            f = k * e.get('forca', 1.0)
            cor = np.array(bgr(e.get('cor', '#FFFFFF')), np.float32)
            F = (F.astype(np.float32) * (1 - f) + cor * f).astype(np.uint8)
        for e, k in self.ativos(t, {'escurecer'}):
            F = cv2.convertScaleAbs(F, alpha=1 - k)
        return F


# ---------------------------------------------------------------- áudio

def ler_audio(path, ini, dur):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, ini):.4f}', '-i', str(path), '-t', f'{dur:.4f}',
                        '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).reshape(-1, 2).copy()


def rampa(n, entrada, saida):
    e = np.ones(n, np.float32)
    a, b = min(n, int(entrada * SR)), min(n, int(saida * SR))
    if a:
        e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b:
        e[-b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return e[:, None]


def parada_fita(x, dur):
    """Fita parando: o fim desacelera (cai o tom e o volume)."""
    n = int(dur * SR)
    if n <= 0 or n >= len(x):
        return x
    cauda = x[-n:]
    u = np.linspace(0, 1, n)
    pos = np.clip(np.cumsum((1 - u) ** 1.5), 0, n - 1)
    idx = np.arange(n)
    lida = np.stack([np.interp(pos, idx, cauda[:, c]) for c in range(2)], 1) * (1 - u[:, None] ** 2.5)
    return np.concatenate([x[:-n], lida.astype(np.float32)])


def filtro(x, tipo, corte, ordem=2):
    sos = signal.butter(ordem, corte, tipo, fs=SR, output='sos')
    return signal.sosfilt(sos, x, axis=0).astype(np.float32)


def gerar_sfx(tipo, d, rng):
    n = max(1, int(d * SR))
    t = np.arange(n) / SR
    u = t / max(t[-1], 1e-6)
    if tipo == 'obturador':
        x = np.zeros(n, np.float32)
        for t0, g in ((0.0, 1.0), (0.055, 0.7)):
            i = int(t0 * SR)
            m = min(n - i, int(0.03 * SR))
            if m <= 0:
                continue
            tt = np.arange(m) / SR
            clique = rng.standard_normal(m) * np.exp(-tt * 260) * g
            x[i:i + m] += filtro(clique, 'highpass', 1800) + 0.5 * np.sin(2 * np.pi * 140 * tt) * np.exp(-tt * 120) * g
        x = x * 0.6
    elif tipo == 'riser':
        ruido = rng.standard_normal(n).astype(np.float32)
        baixo, alto = filtro(ruido, 'lowpass', 1500), filtro(ruido, 'highpass', 4500)
        mist = baixo * (1 - u) + alto * u * 1.4
        f = 180 * (8 ** u)
        tom = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
        x = (mist * 0.5 + tom) * u ** 2.4
        x[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    elif tipo == 'impacto':
        boom = np.sin(2 * np.pi * (52 * t + 30 * (1 - np.exp(-t * 18)) / 18)) * np.exp(-t * 3.2)
        ataque = filtro(rng.standard_normal(n), 'lowpass', 4000) * np.exp(-t * 60)
        cauda = filtro(rng.standard_normal(n), 'lowpass', 600) * np.exp(-t * 2.5) * 0.35
        x = boom * 0.9 + ataque * 0.5 + cauda
    elif tipo == 'whoosh':
        ruido = filtro(filtro(rng.standard_normal(n), 'highpass', 400), 'lowpass', 5000)
        x = ruido * np.sin(np.pi * u ** 0.8) ** 2 * 0.8
    elif tipo == 'reverso':
        ruido = filtro(rng.standard_normal(n), 'highpass', 3000)
        x = ruido * u ** 3 * 0.7
        x[-int(0.008 * SR):] *= np.linspace(1, 0, int(0.008 * SR))
    elif tipo == 'telefone':  # "ring ring" de telefone antigo: dois tons batendo num trinado de ~22 Hz
        tom = np.sin(2 * np.pi * 1300 * t) + 0.8 * np.sin(2 * np.pi * 1650 * t)
        trinado = filtro((np.sin(2 * np.pi * 22 * t) > 0).astype(np.float32), 'lowpass', 180)
        env = np.minimum(1, t / 0.015) * np.minimum(1, (t[-1] - t) / 0.06)
        x = filtro(tom * trinado * env, 'bandpass', [700, 4200])
    elif tipo == 'glitch':  # rajadas digitais curtas (onda quadrada picotada + ruído)
        x = np.zeros(n, np.float32)
        for i0 in range(0, n, int(0.045 * SR)):
            m = min(n - i0, int(rng.uniform(0.012, 0.03) * SR))
            tt = np.arange(m) / SR
            f = rng.uniform(300, 2400)
            x[i0:i0 + m] = np.sign(np.sin(2 * np.pi * f * tt)) * 0.4 + filtro(rng.standard_normal(m), 'highpass', 2000) * 0.5
    else:
        raise ValueError(f'sfx desconhecido: {tipo}')
    x = np.asarray(x, np.float32)
    x /= max(1e-6, np.abs(x).max())
    atraso = int(0.0007 * SR)  # leve abertura estéreo
    return np.stack([x, np.concatenate([np.zeros(atraso, np.float32), x[:-atraso]])], 1)


def mixar(plano, pasta, dur, de=0.0):
    a = plano.get('audio', {})
    n = int(dur * SR) + 1
    musica, resto = np.zeros((n, 2), np.float32), np.zeros((n, 2), np.float32)
    rng = np.random.default_rng(3)

    def por(buf, x, t):
        i = int(round((t - de) * SR))
        j0, j1 = max(0, i), min(n, i + len(x))
        if j1 > j0:
            buf[j0:j1] += x[j0 - i:j1 - i]

    for f in a.get('faixas', []):
        x = ler_audio(pasta / f['arquivo'], f['ini'], f['fim'] - f['ini'])
        if f.get('parada_fita'):
            x = parada_fita(x, f['parada_fita'])
        if f.get('passa_baixa'):
            x = filtro(x, 'lowpass', f['passa_baixa'])
        x = x * rampa(len(x), f.get('entrada', 0.0), f.get('saida', 0.0)) * 10 ** (f.get('ganho', 0) / 20)
        por(musica, x, f['t'])
    for v in a.get('ao_vivo', []):
        x = ler_audio(pasta / v['clipe'], v['ini'], v['d'])
        if v.get('passa_alta'):
            x = filtro(x, 'highpass', v['passa_alta'])
        x = x * rampa(len(x), v.get('entrada', 0.05), v.get('saida', 0.1)) * 10 ** (v.get('ganho', 0) / 20)
        por(resto, x, v['t'])
    for s in a.get('sfx', []):
        x = gerar_sfx(s['tipo'], s.get('d', 1.0), rng) * 10 ** (s.get('ganho', -6) / 20)
        t = s['t'] - (s.get('d', 1.0) if s.get('termina_em') else 0)  # riser/reverso terminam no tempo dado
        por(resto, x, t)
    return musica, resto


def medir_lufs(wav):
    p = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(wav), '-af', 'loudnorm=I=-14:TP=-1:LRA=11:print_format=json',
                        '-f', 'null', '-'], capture_output=True, text=True)
    return json.loads(re.findall(r'\{[^{}]+\}', p.stderr)[-1])


def normalizar(wav, saida, alvo, med=None):
    """Loudnorm em 2 passadas (linear = ganho fixo + limitador de pico)."""
    med = med or medir_lufs(wav)
    af = (f"loudnorm=I={alvo}:TP=-1:LRA=11:measured_I={med['input_i']}:measured_TP={med['input_tp']}:"
          f"measured_LRA={med['input_lra']}:measured_thresh={med['input_thresh']}:offset={med['target_offset']}:linear=true")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-af', af, '-ar', str(SR), str(saida)], check=True)
    return med


# ---------------------------------------------------------------- camadas de motion (HyperFrames)

class Camada:
    """Vídeo com transparência por cima do quadro todo (motion do HyperFrames, MOV ProRes 4444).

    Lê quadro a quadro de um ffmpeg aberto (sem carregar o clipe na RAM); se o
    pedido pula (storyboard), reabre no ponto certo.
    """

    def __init__(self, e, ctx):
        self.e, self.ctx = e, ctx
        self.n0 = int(round(e['t'] * ctx.fps))
        self.n1 = int(round((e['t'] + e['d']) * ctx.fps))
        self.proc, self.prox = None, None

    def abrir(self, j):
        self.fechar()
        ctx = self.ctx
        self.proc = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f"{self.e.get('ini', 0) + j / ctx.fps:.4f}",
                                      '-i', str(ctx.fontes.caminho(self.e['fonte'])), '-an',
                                      '-vf', f'scale={ctx.W}:{ctx.H},fps={ctx.fps}', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-'],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)  # fechar no meio = "broken pipe"
        self.prox = j

    def fechar(self):
        if self.proc:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()
        self.proc = None

    def aplicar(self, F, n):
        if not self.n0 <= n < self.n1:
            if n >= self.n1:
                self.fechar()
            return F
        j = n - self.n0
        if self.proc is None or j != self.prox:
            self.abrir(j)
        tam = self.ctx.W * self.ctx.H * 4
        buf = self.proc.stdout.read(tam)
        self.prox = j + 1
        if len(buf) < tam:
            return F
        G = np.frombuffer(buf, np.uint8).reshape(self.ctx.H, self.ctx.W, 4)
        a = G[..., 3:].astype(np.float32) / 255.0 * self.e.get('opacidade', 1.0)
        return (F.astype(np.float32) * (1 - a) + G[..., :3].astype(np.float32) * a).astype(np.uint8)


# ---------------------------------------------------------------- principal

class Contexto:
    pass


class Montagem:
    """Monta qualquer quadro do plano (o render e o storyboard usam a mesma conta)."""

    def __init__(self, plano, esc=1.0):
        ctx = self.ctx = Contexto()
        ctx.W, ctx.H = int(plano.get('w', 1080) * esc) // 2 * 2, int(plano.get('h', 1920) * esc) // 2 * 2
        ctx.fps = plano.get('fps', 30)
        ctx.fontes = Fontes(RAIZ / plano['brutos'])
        ctx.filmadora = Filmadora(ctx.W, ctx.H)
        self.look = Look(plano.get('look', {}), ctx.W, ctx.H)
        self.efeitos = Efeitos(plano.get('efeitos', []), ctx.W, ctx.H)
        self.textos = [Texto(e, ctx.W / 1080) for e in plano.get('textos', [])]
        self.camadas = [Camada(e, ctx) for e in plano.get('camadas', [])]
        self.planos = sorted((Plano(p, ctx) for p in plano['planos']), key=lambda x: x.p['t'])
        self.atual = None
        self.preto = np.zeros((ctx.H, ctx.W, 3), np.uint8)

    def plano_em(self, n):
        fps = self.ctx.fps
        return next((p for p in self.planos if int(round(p.p['t'] * fps)) <= n < int(round(p.p['t'] * fps)) + p.n), None)

    def quadro(self, n):
        ctx, t = self.ctx, n / self.ctx.fps
        pl = self.plano_em(n)
        if pl is not self.atual:
            if self.atual:
                self.atual.liberar()
            self.atual = pl
            if pl:
                pl.preparar()
        if pl:
            F = pl.quadro(n - int(round(pl.p['t'] * ctx.fps)))
            if pl.p.get('pb'):
                F = cv2.cvtColor(cv2.cvtColor(F, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        else:
            F = self.preto.copy()
        F = self.efeitos.pb(F, t)
        F = self.look.cor(F)
        F = self.efeitos.cor(F, t)
        F = self.efeitos.luz(F, t)
        for cm in self.camadas:  # motion por cima da imagem; grão, vinheta e pulso pegam nele também
            F = cm.aplicar(F, n)
        for tx in self.textos:
            F = tx.aplicar(F, t, ctx.fps)
        F = self.look.acabamento(F)
        return self.efeitos.finais(F, t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('plano')
    ap.add_argument('--previa', action='store_true')
    ap.add_argument('--de', type=float, default=0.0)
    ap.add_argument('--ate', type=float)
    a = ap.parse_args()
    plano = json.loads(Path(a.plano).read_text(encoding='utf-8'))
    pasta = RAIZ / plano['brutos']
    previa = a.previa or a.de > 0 or a.ate is not None
    m = Montagem(plano, 0.5 if previa else 1.0)
    fps = m.ctx.fps
    dur_total = plano['dur']
    de, ate = a.de, min(a.ate or dur_total, dur_total)
    dur = ate - de

    saida = RAIZ / plano['saida']
    if previa:
        saida = saida.with_name(saida.stem + ('-previa' if not a.de and a.ate is None else f'-trecho-{de:g}-{ate:g}') + '.mp4')
    saida.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        musica, resto = mixar(plano, pasta, dur, de)
        sf.write(tmp / 'mix.wav', musica + resto, SR, subtype='FLOAT')
        sf.write(tmp / 'sem_musica.wav', resto, SR, subtype='FLOAT')
        alvo = plano.get('audio', {}).get('lufs', -14)
        med = normalizar(tmp / 'mix.wav', tmp / 'mix_n.wav', alvo)
        ganho = alvo - float(med['input_i'])
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(tmp / 'sem_musica.wav'), '-af',
                        f'volume={ganho:.2f}dB,alimiter=limit=0.89:level=false', '-ar', str(SR), str(tmp / 'sem_n.wav')], check=True)

        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{m.ctx.W}x{m.ctx.H}',
                                '-r', str(fps), '-i', '-', '-i', str(tmp / 'mix_n.wav'), '-map', '0:v', '-map', '1:a',
                                '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                                '-c:v', 'libx264', '-preset', 'veryfast' if previa else 'slow', '-crf', '23' if previa else '18',
                                # teto de bitrate: o grão de filme sem teto vira ~70 Mbps (486 MB em 53 s)
                                '-maxrate', '16M', '-bufsize', '32M', '-profile:v', 'high', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                                '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', '-shortest', str(saida)],
                               stdin=subprocess.PIPE)
        n0, n1 = int(round(de * fps)), int(round(ate * fps))
        inicio = time.time()
        for n in range(n0, n1):
            enc.stdin.write(np.ascontiguousarray(m.quadro(n)).tobytes())
            if (n - n0) % (fps * 5) == 0:
                print(f'  {n / fps:5.1f}s / {ate:.1f}s  ({time.time() - inicio:.0f}s)', flush=True)
        enc.stdin.close()
        enc.wait()
        if enc.returncode:
            raise SystemExit('ffmpeg falhou no encode')
        if not previa:
            sem = saida.with_name(saida.stem + '-sem-musica.mp4')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(saida), '-i', str(tmp / 'sem_n.wav'), '-map', '0:v',
                            '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart',
                            '-shortest', str(sem)], check=True)
    print(f'[ok] {saida}  ({time.time() - inicio:.0f}s, {med["input_i"]} LUFS antes -> {alvo})')


if __name__ == '__main__':
    main()
