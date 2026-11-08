"""Camada de motion do Tyler, The Creator no Lolla (o show como uma ligação).

Uso:
    python motion.py [bloco ...]      (sem nome = todos)

Lê `motion-tempos.json` (escrito pelo roteiro.py: início, duração e marcas de
cada bloco, relativas ao início dele), escreve
`motion-src/compositions/<bloco>.html` e renderiza `motion/<bloco>.mov`
(ProRes 4444 com transparência), que o renderizar.py põe por cima do vídeo.

Blocos: chamada (Tyler ligando, atende, cronômetro), vidro ("DON'T TAP THE
GLASS" e a tela trincando), titulo, mensagem (a fala dele traduzida chegando
como mensagem) e encerrada ("Chamada encerrada" com a duração do show).
"""
import html
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).parent
RAIZ = AQUI.parent.parent
SRC, OUT = AQUI / 'motion-src', AQUI / 'motion'
HF = RAIZ / 'ferramentas' / 'motion' / 'node_modules' / '.bin' / ('hyperframes.cmd' if os.name == 'nt' else 'hyperframes')
FONTES = {'Inter[opsz,wght].ttf': 'Inter.ttf', 'Anton-Regular.ttf': 'Anton-Regular.ttf',
          'InstrumentSerif-Italic.ttf': 'InstrumentSerif-Italic.ttf'}

BASE = """<!doctype html>
<html lang="pt-BR" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      @font-face { font-family: "Inter"; src: url("../assets/Inter.ttf"); font-weight: 100 900; }
      @font-face { font-family: "Anton"; src: url("../assets/Anton-Regular.ttf"); }
      @font-face { font-family: "Serifa"; src: url("../assets/InstrumentSerif-Italic.ttf"); }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      /* fundo transparente: entra por cima do vídeo como camada */
      html, body { width: 1080px; height: 1920px; overflow: hidden; background: transparent; }
      #root { position: relative; width: 100%; height: 100%; font-family: "Inter"; color: #fff; }
      .abs { position: absolute; }
      .centro { left: 0; width: 100%; text-align: center; }
@@CSS@@
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="@@D@@" data-width="1080" data-height="1920" data-fps="30">
@@HTML@@
    </div>
    <script>
      const M = @@MARCAS@@;
      const D = @@D@@;
      const tl = gsap.timeline({ paused: true });
@@JS@@
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""

ICONE_FONE = ('<svg viewBox="0 0 64 64"><path d="M20 8c-3 0-9 4-10 10-1 9 6 22 16 31s21 15 29 14c6-1 10-6 10-9 0-2-1-3-3-4l-10-6'
              'c-2-1-4-1-5 1l-4 4c-6-3-12-9-15-15l4-4c2-1 2-3 1-5L27 11c-1-2-3-3-5-3z" fill="#fff"/></svg>')


def clip(tag, id_, d, conteudo, classe='', extra=''):
    return f'      <{tag} id="{id_}" class="clip {classe}" data-start="0" data-duration="{d}" {extra}>{conteudo}</{tag}>'


def mmss(s):
    s = int(s)
    return f'{s // 60:02d}:{s % 60:02d}'


def chamada(b):
    """Tyler ligando: tela de chamada, toca, atende; vira a pílula com o cronômetro."""
    d = b['d']
    css = """      #veu { left: 0; top: 0; width: 1080px; height: 1920px;
             background: linear-gradient(180deg, rgba(10, 6, 8, 0.72) 0%, rgba(10, 6, 8, 0.45) 45%, rgba(10, 6, 8, 0.8) 100%); }
      #tipo { top: 300px; font-size: 38px; font-weight: 400; color: rgba(235, 235, 245, 0.7); }
      #nome { top: 352px; font-size: 80px; font-weight: 500; letter-spacing: -0.02em; }
      #foto { left: 400px; top: 560px; width: 280px; height: 280px; border-radius: 50%; overflow: hidden;
              box-shadow: 0 20px 60px rgba(0, 0, 0, 0.6); }
      #foto img { width: 100%; height: 100%; object-fit: cover; }
      .onda { left: 400px; top: 560px; width: 280px; height: 280px; border-radius: 50%; border: 4px solid rgba(255, 255, 255, 0.55); opacity: 0; }
      .botao { top: 1460px; width: 170px; height: 170px; border-radius: 50%; }
      .botao svg { position: absolute; left: 45px; top: 45px; width: 80px; height: 80px; }
      #recusa { left: 180px; background: #ff3b30; }
      #recusa svg { transform: rotate(135deg); }
      #aceita { left: 730px; background: #34c759; }
      .rot { top: 1650px; width: 300px; font-size: 34px; color: rgba(255, 255, 255, 0.9); text-align: center; }
      #r1 { left: 115px; } #r2 { left: 665px; }
      #pilula { left: 290px; top: 60px; width: 500px; height: 92px; border-radius: 46px; background: #000;
                display: flex; align-items: center; padding: 0 30px; gap: 18px; opacity: 0; }
      #pilula img { width: 56px; height: 56px; border-radius: 50%; object-fit: cover; }
      #pnome { font-size: 30px; font-weight: 500; flex: 1; }
      #tempo { font-size: 30px; font-weight: 500; color: #34c759; font-variant-numeric: tabular-nums; }"""
    av = '<img src="../assets/avatar.jpg" />'
    corpo = '\n'.join([
        clip('div', 'veu', d, '', 'abs'),
        clip('div', 'tipo', d, 'celular', 'abs centro'),
        clip('div', 'nome', d, 'Tyler, The Creator', 'abs centro'),
        *[clip('div', f'onda{i}', d, '', 'abs onda') for i in range(3)],
        clip('div', 'foto', d, av, 'abs'),
        clip('div', 'recusa', d, ICONE_FONE, 'abs botao'),
        clip('div', 'aceita', d, ICONE_FONE, 'abs botao'),
        clip('div', 'r1', d, 'Recusar', 'abs rot'),
        clip('div', 'r2', d, 'Aceitar', 'abs rot'),
        clip('div', 'pilula', d, f'{av}<span id="pnome">Tyler, The Creator</span><span id="tempo">00:00</span>', 'abs'),
    ])
    js = """      const tela = ["#veu", "#tipo", "#nome", "#foto", "#recusa", "#aceita", "#r1", "#r2", ".onda"];
      tl.from(["#tipo", "#nome"], { y: -50, opacity: 0, duration: 0.4, stagger: 0.06, ease: "power3.out" }, 0);
      tl.from("#veu", { opacity: 0, duration: 0.3 }, 0);
      tl.from("#foto", { scale: 0.6, opacity: 0, duration: 0.45, ease: "back.out(1.8)" }, 0.1);
      tl.from(["#recusa", "#aceita", "#r1", "#r2"], { y: 120, opacity: 0, duration: 0.45, stagger: 0.05, ease: "power3.out" }, 0.15);
      // toca: ondas saindo da foto e o celular vibrando a cada toque
      M.toques.forEach((t) => {
        for (let i = 0; i < 3; i++) tl.fromTo("#onda" + i, { scale: 1, opacity: 0.6 }, { scale: 1.7, opacity: 0, duration: 0.9, ease: "power2.out" }, t + i * 0.18);
        tl.to("#foto", { x: 7, duration: 0.04, yoyo: true, repeat: 5, ease: "none" }, t);
        tl.to("#aceita", { y: -14, duration: 0.18, yoyo: true, repeat: 1, ease: "power1.inOut" }, t);
      });
      // atende: o botão afunda, a tela sobe e fica só a pílula com o cronômetro
      tl.to("#aceita", { scale: 0.86, duration: 0.08, yoyo: true, repeat: 1 }, M.atende - 0.1);
      tl.to(tela, { opacity: 0, y: -60, duration: 0.3, ease: "power2.in" }, M.atende);
      tl.fromTo("#pilula", { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.35, ease: "back.out(1.6)" }, M.atende + 0.15);
      for (let s = 1; M.atende + s < D; s++) tl.set("#tempo", { textContent: "00:" + String(s).padStart(2, "0") }, M.atende + s);
      tl.to("#pilula", { opacity: 0, duration: 0.25 }, D - 0.25);"""
    return css, corpo, js


def vidro(b):
    """"DON'T TAP THE GLASS": uma palavra por vez; no "glass" a tela trinca."""
    d = b['d']
    raios = []
    import math
    for i, ang in enumerate(range(0, 360, 33)):
        r = 260 + (i * 97) % 240
        a = math.radians(ang + (i * 13) % 17)
        mx, my = 540 + math.cos(a) * r * 0.45 + (i % 3 - 1) * 18, 960 + math.sin(a) * r * 0.45 + (i % 2) * 14
        raios.append(f'<path class="raio" d="M540 960 L{mx:.0f} {my:.0f} L{540 + math.cos(a) * r:.0f} {960 + math.sin(a) * r:.0f}" />')
    css = """      .palavra { top: 790px; font-family: "Anton"; font-size: 300px; line-height: 1; opacity: 0;
                 text-shadow: 0 10px 40px rgba(0, 0, 0, 0.6); }
      #trinca { left: 0; top: 0; }
      .raio { fill: none; stroke: rgba(255, 255, 255, 0.85); stroke-width: 4; stroke-linejoin: round; }
      #anel { fill: none; stroke: rgba(255, 255, 255, 0.7); stroke-width: 3; }
      #toque { left: 480px; top: 900px; width: 120px; height: 120px; border-radius: 50%; background: rgba(255, 255, 255, 0.55); opacity: 0; }"""
    palavras = [('dont', "DON'T"), ('tap', 'TAP'), ('the', 'THE'), ('glass', 'GLASS')]
    corpo = '\n'.join([
        *[clip('div', f'w_{k}', d, html.escape(w), 'abs centro palavra') for k, w in palavras],
        clip('div', 'toque', d, '', 'abs'),
        clip('svg', 'trinca', d, ''.join(raios) + '<path id="anel" d="M470 930 L520 890 L600 905 L625 970 L585 1030 L505 1035 L465 990 Z" />',
             'abs', 'width="1080" height="1920" viewBox="0 0 1080 1920"'),
    ])
    js = """      const ws = ["dont", "tap", "the", "glass"];
      ws.forEach((w, i) => {
        tl.fromTo("#w_" + w, { opacity: 0, scale: 1.25 }, { opacity: 1, scale: 1, duration: 0.12, ease: "power3.out" }, M[w]);
        if (i < 3) tl.set("#w_" + w, { opacity: 0 }, M[ws[i + 1]]);
      });
      // o dedo bate no vidro e trinca
      document.querySelectorAll(".raio").forEach((p) => { const L = p.getTotalLength(); p.style.strokeDasharray = L; p.style.strokeDashoffset = L; });
      tl.fromTo("#toque", { scale: 0.3, opacity: 0.9 }, { scale: 2.4, opacity: 0, duration: 0.35, ease: "power2.out" }, M.glass);
      tl.to(".raio", { strokeDashoffset: 0, duration: 0.18, stagger: 0.012, ease: "power4.out" }, M.glass + 0.02);
      tl.from("#anel", { opacity: 0, duration: 0.05 }, M.glass + 0.02);
      tl.to("#w_glass", { x: 10, duration: 0.03, yoyo: true, repeat: 5 }, M.glass + 0.02);
      tl.to(["#trinca", "#w_glass"], { opacity: 0, duration: 0.3 }, D - 0.3);"""
    return css, corpo, js


def titulo(b):
    d = b['d']
    css = """      #tyler { top: 700px; font-family: "Anton"; font-size: 250px; line-height: 0.95; letter-spacing: 0.01em;
               text-shadow: 0 12px 50px rgba(0, 0, 0, 0.65); }
      #tyler .l { display: inline-block; overflow: hidden; vertical-align: bottom; }
      #tyler .l span { display: inline-block; }
      #creator { top: 950px; font-family: "Serifa"; font-size: 150px; color: #ffd0c4; text-shadow: 0 10px 40px rgba(0, 0, 0, 0.6); }
      #lolla { top: 1160px; font-size: 32px; font-weight: 600; letter-spacing: 0.42em; color: rgba(255, 255, 255, 0.85); }"""
    letras = ''.join(f'<span class="l"><span>{html.escape(c)}</span></span>' for c in 'TYLER,')
    corpo = '\n'.join([clip('div', 'tyler', d, letras, 'abs centro'), clip('div', 'creator', d, 'the creator', 'abs centro'),
                       clip('div', 'lolla', d, 'LOLLAPALOOZA BRASIL · 22.03.2026', 'abs centro')])
    js = """      tl.from("#tyler .l span", { yPercent: 110, duration: 0.45, stagger: 0.05, ease: "power4.out" }, 0);
      tl.from("#creator", { opacity: 0, y: 30, filter: "blur(12px)", duration: 0.5, ease: "power3.out" }, 0.35);
      tl.from("#lolla", { opacity: 0, letterSpacing: "0.9em", duration: 0.7, ease: "power3.out" }, 0.6);
      tl.to(["#tyler", "#creator", "#lolla"], { opacity: 0, y: -30, duration: 0.25, ease: "power2.in" }, D - 0.25);"""
    return css, corpo, js


def mensagem(b):
    """A fala dele traduzida chegando como mensagem do Tyler."""
    d = b['d']
    css = """      #de { left: 90px; top: 1170px; font-size: 30px; color: rgba(235, 235, 245, 0.7); }
      .bolha { left: 70px; max-width: 860px; padding: 28px 44px; border-radius: 54px 54px 54px 14px; background: rgba(58, 58, 60, 0.96);
               font-size: 54px; line-height: 1.2; box-shadow: 0 16px 40px rgba(0, 0, 0, 0.45); transform-origin: 0% 100%; }
      #b1 { top: 1220px; } #b2 { top: 1380px; }
      .ponto { display: inline-block; width: 18px; height: 18px; border-radius: 50%; background: rgba(235, 235, 245, 0.7); margin: 0 6px; }
      #digitando { left: 70px; top: 1220px; padding: 34px 40px; border-radius: 54px 54px 54px 14px; background: rgba(58, 58, 60, 0.96); }"""
    corpo = '\n'.join([
        clip('div', 'de', d, 'Tyler, The Creator', 'abs'),
        clip('div', 'digitando', d, '<span class="ponto"></span><span class="ponto"></span><span class="ponto"></span>', 'abs'),
        clip('div', 'b1', d, html.escape(b['textos'][0]), 'abs bolha'),
        clip('div', 'b2', d, html.escape(b['textos'][1]), 'abs bolha'),
    ])
    js = """      tl.from(["#de", "#digitando"], { opacity: 0, y: 20, duration: 0.25 }, 0);
      [0, 1, 2].forEach((i) => tl.to(`#digitando .ponto:nth-child(${i + 1})`, { y: -10, duration: 0.18, yoyo: true, repeat: 3, ease: "sine.inOut" }, 0.1 + i * 0.12));
      tl.set("#digitando", { opacity: 0 }, M.b1);
      tl.fromTo("#b1", { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.7)" }, M.b1);
      tl.fromTo("#b2", { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.7)" }, M.b2);
      tl.to(["#de", "#b1", "#b2"], { opacity: 0, y: -24, duration: 0.25, ease: "power2.in" }, D - 0.25);"""
    return css, corpo, js


def encerrada(b):
    d = b['d']
    css = """      #veu2 { left: 0; top: 0; width: 1080px; height: 1920px; background: rgba(8, 5, 6, 0.6); }
      #foto2 { left: 430px; top: 520px; width: 220px; height: 220px; border-radius: 50%; overflow: hidden; }
      #foto2 img { width: 100%; height: 100%; object-fit: cover; }
      #nome2 { top: 780px; font-size: 76px; font-weight: 500; letter-spacing: -0.02em; }
      #fim { top: 885px; font-size: 40px; color: rgba(235, 235, 245, 0.75); }
      #dur { top: 945px; font-size: 64px; font-weight: 300; font-variant-numeric: tabular-nums; }
      #encerra { left: 455px; top: 1420px; width: 170px; height: 170px; border-radius: 50%; background: #ff3b30; }
      #encerra svg { position: absolute; left: 45px; top: 45px; width: 80px; height: 80px; transform: rotate(135deg); }
      #local { top: 1660px; font-size: 30px; font-weight: 600; letter-spacing: 0.4em; color: rgba(255, 255, 255, 0.8); }"""
    corpo = '\n'.join([
        clip('div', 'veu2', d, '', 'abs'),
        clip('div', 'foto2', d, '<img src="../assets/avatar.jpg" />', 'abs'),
        clip('div', 'nome2', d, 'Tyler, The Creator', 'abs centro'),
        clip('div', 'fim', d, 'Chamada encerrada', 'abs centro'),
        clip('div', 'dur', d, html.escape(b['duracao']), 'abs centro'),
        clip('div', 'encerra', d, ICONE_FONE, 'abs'),
        clip('div', 'local', d, 'LOLLAPALOOZA BRASIL · 22.03.2026', 'abs centro'),
    ])
    js = """      tl.from("#veu2", { opacity: 0, duration: 0.4 }, 0);
      tl.from("#encerra", { scale: 0, duration: 0.35, ease: "back.out(2)" }, 0);
      tl.to("#encerra", { scale: 0.86, duration: 0.08, yoyo: true, repeat: 1 }, 0.45);
      tl.from(["#foto2", "#nome2", "#fim", "#dur"], { opacity: 0, y: 30, duration: 0.45, stagger: 0.08, ease: "power3.out" }, 0.6);
      tl.to("#encerra", { opacity: 0, y: 40, duration: 0.3 }, 1.2);
      tl.from("#local", { opacity: 0, letterSpacing: "0.9em", duration: 0.8, ease: "power3.out" }, 1.3);"""
    return css, corpo, js


BLOCOS = {'chamada': chamada, 'vidro': vidro, 'titulo': titulo, 'mensagem': mensagem, 'encerrada': encerrada}


def ambiente():
    env = dict(os.environ, HYPERFRAMES_SKIP_SKILLS='1')
    env['PATH'] = r'C:\yt-dlp' + os.pathsep + env.get('PATH', '')
    return env


def preparar():
    if not (SRC / 'hyperframes.json').exists():  # o init recusa pasta que já existe (o avatar mora em assets/)
        tmp = AQUI / 'motion-src-init'
        shutil.rmtree(tmp, ignore_errors=True)
        subprocess.run([str(HF), 'init', tmp.name, '--example=blank', '--resolution=portrait', '--non-interactive',
                        '--skip-skills'], cwd=AQUI, check=True, env=ambiente(), capture_output=True)
        SRC.mkdir(exist_ok=True)
        for f in tmp.iterdir():
            if not (SRC / f.name).exists():
                shutil.move(str(f), str(SRC / f.name))
        shutil.rmtree(tmp, ignore_errors=True)
    (SRC / 'assets').mkdir(exist_ok=True)
    for arq, nome in FONTES.items():
        if not (SRC / 'assets' / nome).exists():
            shutil.copy(RAIZ / '04-assets' / 'fontes' / arq, SRC / 'assets' / nome)
    (SRC / 'compositions').mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)


def main():
    tempos = json.loads((AQUI / 'motion-tempos.json').read_text(encoding='utf-8'))['blocos']
    nomes = sys.argv[1:] or list(tempos)
    preparar()
    for nome in nomes:
        b = tempos[nome]
        css, corpo, js = BLOCOS[nome](b)
        pagina = BASE
        for chave, valor in (('@@CSS@@', css), ('@@HTML@@', corpo), ('@@JS@@', js), ('@@D@@', str(b['d'])),
                             ('@@MARCAS@@', json.dumps(b['marcas']))):
            pagina = pagina.replace(chave, valor)
        (SRC / 'compositions' / f'{nome}.html').write_text(pagina, encoding='utf-8')
        r = subprocess.run([str(HF), 'render', '-c', f'compositions/{nome}.html', '--format', 'mov', '--workers', '1',
                            '--quiet', '-o', str(OUT / f'{nome}.mov')], cwd=SRC, env=ambiente(), capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f'[{nome}] render falhou:\n{(r.stdout + r.stderr)[-2000:]}')
        print(f'[{nome}] {OUT / (nome + ".mov")}  ({b["d"]:.2f} s)')


if __name__ == '__main__':
    main()
