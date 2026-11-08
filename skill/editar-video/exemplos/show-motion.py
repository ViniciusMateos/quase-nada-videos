"""Camada de motion do Tons de Marrom v4 (HyperFrames).

Uso:
    python motion.py [bloco ...]      (sem nome = todos)

Lê `motion-tempos.json` (escrito pelo roteiro.py, tempos da voz isolada),
escreve `motion-src/compositions/<bloco>.html` e renderiza cada bloco em
`motion/<bloco>.mov` (ProRes 4444 com transparência). O renderizar.py encaixa
cada MOV como camada no tempo certo.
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
FONTES = {'InstrumentSerif-Italic.ttf': 'Serifa', 'Anton-Regular.ttf': 'Anton', 'Oswald[wght].ttf': 'Sans',
          'PinyonScript-Regular.ttf': 'Assinatura'}

BASE = """<!doctype html>
<html lang="pt-BR" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      @font-face { font-family: "Serifa"; src: url("../assets/InstrumentSerif-Italic.ttf"); }
      @font-face { font-family: "Anton"; src: url("../assets/Anton-Regular.ttf"); }
      @font-face { font-family: "Sans"; src: url("../assets/Oswald.ttf"); font-weight: 200 700; }
      @font-face { font-family: "Assinatura"; src: url("../assets/PinyonScript-Regular.ttf"); }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      /* fundo transparente: entra por cima do vídeo como camada */
      html, body { width: 1080px; height: 1920px; overflow: hidden; background: transparent; }
      #root { position: relative; width: 100%; height: 100%; }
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


def clip(tag, id_, d, conteudo, classe=''):
    return f'      <{tag} id="{id_}" class="clip {classe}" data-start="0" data-duration="{d}">{conteudo}</{tag}>'


def letras(texto, classe):
    return ''.join(f'<span class="{classe}">{"&nbsp;" if c == " " else html.escape(c)}</span>' for c in texto)


def marrom(b):
    d = b['d']
    css = """      #tons { position: absolute; top: 770px; width: 100%; text-align: center; font-family: "Serifa"; font-size: 150px;
              color: #f7ebdd; text-shadow: 0 8px 30px rgba(0, 0, 0, 0.55); }
      #tons .c { display: inline-block; }
      #marrom { position: absolute; top: 925px; width: 100%; text-align: center; font-family: "Anton"; font-size: 262px;
                line-height: 1.1; letter-spacing: 0.01em; }
      #marrom .l { display: inline-block; overflow: hidden; vertical-align: bottom; padding: 0 3px; }
      #marrom .l span { display: inline-block; color: transparent; -webkit-background-clip: text; background-clip: text;
                        background-image: linear-gradient(100deg, #8a4a1c 0%, #e3a869 35%, #ffe6c2 50%, #e3a869 65%, #8a4a1c 100%);
                        background-size: 300% 100%; background-position: 100% 0;
                        filter: drop-shadow(0 10px 26px rgba(122, 62, 18, 0.7)); }"""
    corpo = '\n'.join([clip('div', 'tons', d, letras('tons de', 'c')),
                       clip('div', 'marrom', d, ''.join(f'<span class="l"><span>{c}</span></span>' for c in 'MARROM'))])
    js = """      tl.from("#tons .c", { opacity: 0, y: 24, filter: "blur(10px)", duration: 0.28, stagger: 0.03, ease: "power3.out" }, M.tons);
      tl.from("#marrom .l span", { yPercent: 112, duration: 0.42, stagger: 0.045, ease: "power4.out" }, M.marrom);
      tl.to("#marrom .l span", { backgroundPosition: "0% 0", duration: 0.75, ease: "power1.inOut" }, M.marrom + 0.25);"""
    return css, corpo, js


def mensagem(b):
    d = b['d']
    palavras = ''.join(f'<span class="w" id="w{i}">{"" if i == 0 else " "}{html.escape(w)}</span>'
                       for i, w in enumerate(b['palavras']))
    frase = html.escape(' '.join(b['palavras']))
    css = """      #barra { position: absolute; left: 60px; top: 1392px; width: 960px; height: 124px; border-radius: 62px;
               background: rgba(28, 28, 30, 0.94); border: 2px solid rgba(255, 255, 255, 0.14);
               box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45); }
      #texto { position: absolute; left: 46px; top: 22px; font-family: "Sans"; font-weight: 400; font-size: 62px; color: #f2f2f7;
               white-space: nowrap; }
      #texto .w { opacity: 0; }
      #cursor { display: inline-block; width: 5px; height: 64px; background: #0a84ff; vertical-align: -10px; margin-left: 6px; }
      #enviar { position: absolute; right: 16px; top: 17px; width: 86px; height: 86px; border-radius: 50%; background: #0a84ff; }
      #enviar svg { position: absolute; left: 21px; top: 21px; width: 44px; height: 44px; }
      #balao { position: absolute; right: 60px; top: 1206px; padding: 32px 50px; border-radius: 58px 58px 14px 58px;
               background: linear-gradient(180deg, #2c93ff, #0a7cff); font-family: "Sans"; font-weight: 400; font-size: 64px;
               color: #fff; box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45); transform-origin: 100% 100%; white-space: nowrap; }
      #entregue { position: absolute; right: 78px; top: 1350px; font-family: "Sans"; font-size: 32px;
                  color: rgba(235, 235, 245, 0.65); }"""
    seta = ('<svg viewBox="0 0 40 40"><path d="M20 32 V9 M10 18 L20 8 L30 18" fill="none" stroke="#fff" stroke-width="5" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    corpo = '\n'.join([
        clip('div', 'barra', d, f'<div id="texto">{palavras}<span id="cursor"></span></div><div id="enviar">{seta}</div>'),
        clip('div', 'balao', d, frase),
        clip('div', 'entregue', d, 'Entregue'),
    ])
    js = """      tl.from("#barra", { y: 70, opacity: 0, duration: 0.3, ease: "power3.out" }, 0);
      // cursor pisca até a 1ª palavra, depois fica aceso enquanto digita
      for (let k = 0; 0.15 + k * 0.25 < M.p0; k++) tl.set("#cursor", { opacity: k % 2 ? 1 : 0 }, 0.15 + k * 0.25);
      tl.set("#cursor", { opacity: 1 }, M.p0);
      for (let i = 0; i < 6; i++) tl.set("#w" + i, { opacity: 1 }, M["p" + i]);
      // enviar: botão aperta, o texto sai da barra e vira balão azul
      tl.to("#enviar", { scale: 0.82, duration: 0.07, yoyo: true, repeat: 1, ease: "power1.inOut" }, M.envia - 0.08);
      tl.set(["#texto", "#cursor"], { opacity: 0 }, M.envia);
      tl.fromTo("#balao", { opacity: 0, scale: 0.35, y: 140 }, { opacity: 1, scale: 1, y: 0, duration: 0.45, ease: "back.out(1.7)" }, M.envia);
      tl.fromTo("#entregue", { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: 0.25, ease: "power2.out" }, M.envia + 0.45);
      tl.to(["#balao", "#entregue", "#barra"], { opacity: 0, y: -24, duration: 0.25, ease: "power2.in" }, D - 0.26);"""
    return css, corpo, js


def neon(b):
    d = b['d']
    css = """      .neon { position: absolute; width: 100%; text-align: center; font-family: "Serifa"; opacity: 0; color: #fff3e3;
              text-shadow: 0 0 4px #fff, 0 0 12px #ffd2a1, 0 0 26px #ff9e5e, 0 0 52px #ff6a3d, 0 0 96px #ff4f2e, 0 0 140px #ff4f2e; }
      #n1 { top: 760px; font-size: 340px; }
      #n2 { top: 600px; font-size: 260px; color: #fff7d6;
            text-shadow: 0 0 4px #fff, 0 0 12px #ffe58a, 0 0 26px #ffd84d, 0 0 52px #ffb21e, 0 0 96px #ff8a00, 0 0 140px #ff8a00; }
      #n3 { top: 860px; font-size: 340px; }"""
    corpo = '\n'.join([clip('div', 'n1', d, 'nada', 'neon'), clip('div', 'n2', d, 'mais', 'neon'),
                       clip('div', 'n3', d, 'nada', 'neon')])
    js = """      // neon acendendo: pisca até firmar; chia de vez em quando; apaga piscando
      const acende = (s, t) => [[0, 0], [0.03, 1], [0.07, 0.15], [0.1, 0.9], [0.16, 0.3], [0.2, 1]].forEach(([dt, o]) => tl.set(s, { opacity: o }, t + dt));
      const apaga = (s, t) => [[0, 0.4], [0.04, 1], [0.08, 0.1], [0.12, 0]].forEach(([dt, o]) => tl.set(s, { opacity: o }, t + dt));
      const chia = (s, t0, t1) => [0.37, 0.81, 1.23, 1.66].forEach((p) => {
        if (t0 + p + 0.05 < t1) { tl.set(s, { opacity: 0.55 }, t0 + p); tl.set(s, { opacity: 1 }, t0 + p + 0.04); }
      });
      acende("#n1", M.nada1); chia("#n1", M.nada1 + 0.2, M.apaga1); apaga("#n1", M.apaga1);
      acende("#n2", M.mais); chia("#n2", M.mais + 0.25, D - 0.16);
      acende("#n3", M.nada2); chia("#n3", M.nada2 + 0.4, D - 0.16);
      apaga(["#n2", "#n3"], D - 0.14);"""
    return css, corpo, js


def assinatura(b):
    d = b['d']
    css = """      #nome { position: absolute; top: 1500px; width: 100%; text-align: center; font-family: "Assinatura"; font-size: 160px;
              color: #f7ebdd; text-shadow: 0 6px 24px rgba(0, 0, 0, 0.6); clip-path: inset(0 100% 0 0); }
      #traco { position: absolute; left: 0; top: 0; }
      #local { position: absolute; top: 1716px; width: 100%; text-align: center; font-family: "Sans"; font-weight: 500;
               font-size: 36px; color: #e8dccb; letter-spacing: 0.42em; text-shadow: 0 4px 16px rgba(0, 0, 0, 0.6); }"""
    corpo = '\n'.join([
        clip('div', 'nome', d, 'Ryan Fidelis'),
        clip('svg', 'traco', d, '<path id="linha" d="M330 1690 Q540 1704 750 1686" fill="none" stroke="#e3a869" '
                                 'stroke-width="4" stroke-linecap="round" stroke-dasharray="700" stroke-dashoffset="700" />'),
        clip('div', 'local', d, 'SESC POMPEIA · 10.09.2026'),
    ]).replace('<svg id="traco"', '<svg id="traco" width="1080" height="1920" viewBox="0 0 1080 1920"')
    js = """      tl.to("#nome", { clipPath: "inset(0 0% 0 0)", duration: 1.1, ease: "power1.inOut" }, M.nome);
      tl.to("#linha", { strokeDashoffset: 0, duration: 0.6, ease: "power2.out" }, M.nome + 0.8);
      tl.from("#local", { opacity: 0, letterSpacing: "0.9em", duration: 0.8, ease: "power3.out" }, M.local);"""
    return css, corpo, js


BLOCOS = {'marrom': marrom, 'mensagem': mensagem, 'neon': neon, 'assinatura': assinatura}


def preparar():
    if not (SRC / 'hyperframes.json').exists():
        SRC.mkdir(parents=True, exist_ok=True)
        subprocess.run([str(HF), 'init', SRC.name, '--example=blank', '--resolution=portrait', '--non-interactive',
                        '--skip-skills'], cwd=AQUI, check=True, env=ambiente(), capture_output=True)
    (SRC / 'assets').mkdir(exist_ok=True)
    for arq in FONTES:
        destino = SRC / 'assets' / ('Oswald.ttf' if arq.startswith('Oswald') else arq)
        if not destino.exists():
            shutil.copy(RAIZ / '04-assets' / 'fontes' / arq, destino)
    (SRC / 'compositions').mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)


def ambiente():
    env = dict(os.environ, HYPERFRAMES_SKIP_SKILLS='1')
    env['PATH'] = r'C:\yt-dlp' + os.pathsep + env.get('PATH', '')
    return env


def main():
    tempos = json.loads((AQUI / 'motion-tempos.json').read_text(encoding='utf-8'))['blocos']
    nomes = sys.argv[1:] or list(BLOCOS)
    preparar()
    for nome in nomes:
        b = tempos[nome]
        css, corpo, js = BLOCOS[nome](b)
        pagina = BASE
        for chave, valor in (('@@CSS@@', css), ('@@HTML@@', corpo), ('@@JS@@', js), ('@@D@@', str(b['d'])),
                             ('@@MARCAS@@', json.dumps(b['marcas']))):
            pagina = pagina.replace(chave, valor)
        comp = SRC / 'compositions' / f'{nome}.html'
        comp.write_text(pagina, encoding='utf-8')
        r = subprocess.run([str(HF), 'render', '-c', f'compositions/{nome}.html', '--format', 'mov', '--workers', '1',
                            '--quiet', '-o', str(OUT / f'{nome}.mov')], cwd=SRC, env=ambiente(), capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f'[{nome}] render falhou:\n{(r.stdout + r.stderr)[-2000:]}')
        print(f'[{nome}] {OUT / (nome + ".mov")}  ({b["d"]:.2f} s)')


if __name__ == '__main__':
    main()
