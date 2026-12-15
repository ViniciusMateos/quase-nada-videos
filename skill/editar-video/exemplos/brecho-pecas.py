"""Vídeo mostrando peças (brechó/bazar): de um bruto corrido, cada peça vira frente, costas e etiqueta em corte seco.

Copie pra 05-trabalho/<video>/ e troque VIDEO e PECAS. Os brutos ficam em 01-brutos/<video>/.

    python brecho-pecas.py tiras          tiras de 4 fps com o tempo do bruto, pra escolher as tomadas (janela folgada)
    python brecho-pecas.py                 720p: uma peça por arquivo + vídeo inteiro + versão leve + índice
    python brecho-pecas.py --max           1080x1920, crf 14, pra ele editar em cima
    python brecho-pecas.py 12 30           re-renderiza só essas peças e remonta

O que ele aprovou (12/12/2026):
- Por peça: frente ~1 s, costas ~1 s, etiqueta/detalhe ~1,2 s, e já a próxima. Janela inteira ficou "muito longa".
- Só tomada PARADA. Peça que nunca para de costas fica só com a frente.
- Cada peça aparece UMA vez, mesmo que esteja em dois brutos. A lista de peças dele é a fonte da verdade.
- Câmera frontal grava espelhado: hflip no vídeo todo, senão a etiqueta não dá pra ler e o lado troca no corte.
"""
import re
import subprocess
import sys
import unicodedata
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
VIDEO = AQUI.name
BRUTOS = RAIZ / '01-brutos' / VIDEO
SAIDA = RAIZ / '06-saida' / VIDEO
MAX = '--max' in sys.argv
ESPELHADO = True  # gravado na câmera frontal

# (bruto, [(ini, fim, tipo)], nome) em segundos do bruto. F = frente, B = costas, D = etiqueta/detalhe, nessa ordem.
PECAS = [
    ('IMG_0001.MP4', [(90.5, 91.6, 'F'), (94.0, 95.1, 'B')], 'jaqueta jeans'),
    ('IMG_0001.MP4', [(212.2, 213.4, 'F')], 'regata branca'),
    ('IMG_0002.MOV', [(145.1, 146.1, 'F'), (147.0, 147.8, 'B'), (151.3, 152.6, 'D')], 'moletom preto'),
]


def ff(*args):
    return subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, args)], check=True, capture_output=True).stdout


def duracao(p):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)],
                                check=True, capture_output=True, text=True).stdout)


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def fonte(tam):
    return ImageFont.truetype(str(RAIZ / '04-assets' / 'fontes' / 'ArchivoBlack-Regular.ttf'), tam)


def tiras(W=80, H=142, col=24, por_folha=10):
    """Cada peça em 4 fps, 0,75 s antes e 1,25 s depois, com o tempo do bruto escrito em cada quadro."""
    linhas = []
    for i, (bruto, tomadas, _) in enumerate(PECAS, 1):
        a = max(0, min(t[0] for t in tomadas) - 0.75)
        b = max(t[1] for t in tomadas) + 1.25
        raw = ff('-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', BRUTOS / bruto, '-vf', f'fps=4,scale={W}:{H}',
                 '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-')
        n = W * H * 3
        ims = [Image.frombytes('RGB', (W, H), raw[k * n:(k + 1) * n]) for k in range(len(raw) // n)]
        for r in range(0, len(ims), col):
            row = Image.new('RGB', (60 + col * W, H))
            d = ImageDraw.Draw(row)
            if r == 0:
                d.text((6, 50), f'{i:02d}', font=fonte(26), fill=(255, 210, 31))
            for k, im in enumerate(ims[r:r + col]):
                x = 60 + k * W
                row.paste(im, (x, 0))
                d.rectangle([x, H - 16, x + 48, H], fill='black')
                d.text((x + 2, H - 16), f'{a + (r + k) * 0.25:.2f}', font=fonte(12), fill='white')
            linhas.append(row)
    (AQUI / 'tiras').mkdir(exist_ok=True)
    for s in range(0, len(linhas), por_folha):
        g = linhas[s:s + por_folha]
        folha = Image.new('RGB', (g[0].width, len(g) * (H + 3)), 'gray')
        for k, r in enumerate(g):
            folha.paste(r, (0, k * (H + 3)))
        folha.save(AQUI / 'tiras' / f'tira-{s // por_folha + 1:02d}.jpg', quality=82)
    print(f'{len(linhas)} linhas em {AQUI / "tiras"}')


def render(bruto, tomadas, destino):
    res = '1080:1920' if MAX else '720:1280'
    entradas, filtros = [], []
    for k, (a, b, _) in enumerate(tomadas):
        d = b - a
        entradas += ['-ss', a, '-t', f'{d:.3f}', '-i', BRUTOS / bruto]
        filtros.append(f'[{k}:v]setpts=PTS-STARTPTS,{"hflip," if ESPELHADO else ""}scale={res}:flags=lanczos,setsar=1,'
                       f'fps=30[v{k}];[{k}:a]asetpts=PTS-STARTPTS,aresample=48000,afade=t=in:d=0.012,'
                       f'afade=t=out:st={d - 0.012:.3f}:d=0.012[a{k}]')
    n = len(tomadas)
    filtros.append(''.join(f'[v{k}][a{k}]' for k in range(n)) + f'concat=n={n}:v=1:a=1[v][a]')
    tmp = destino.with_suffix('.tmp.mp4')
    ff(*entradas, '-filter_complex', ';'.join(filtros), '-map', '[v]', '-map', '[a]', '-c:v', 'libx264',
       '-preset', 'slow' if MAX else 'veryfast', '-crf', 14 if MAX else 18, '-pix_fmt', 'yuv420p',
       '-c:a', 'aac', '-b:a', '256k' if MAX else '160k', tmp)
    # o ffmpeg às vezes deixa a flag de rotação do bruto no arquivo, com os pixels já em pé: o celular abriria deitado
    ff('-display_rotation', 0, '-i', tmp, '-c', 'copy', '-movflags', '+faststart', destino)
    tmp.unlink()


def indice(arqs, destino, W=200, H=356, col=8):
    """Uma miniatura por peça com número, nome e o minuto em que ela entra, pra ele dizer "tira a 12"."""
    img = Image.new('RGB', (col * W, -(-len(arqs) // col) * (H + 40)), (20, 20, 20))
    d = ImageDraw.Draw(img)
    t0 = 0.0
    for i, (arq, (_, _, nome)) in enumerate(zip(arqs, PECAS)):
        dur = duracao(arq)
        png = ff('-ss', f'{dur * 0.3:.2f}', '-i', arq, '-frames:v', 1, '-vf', f'scale={W}:{H}', '-f', 'image2pipe',
                 '-c:v', 'png', '-')
        x, y = (i % col) * W, (i // col) * (H + 40)
        img.paste(Image.open(BytesIO(png)).convert('RGB'), (x, y))
        d.rectangle([x, y, x + 52, y + 38], fill='black')
        d.text((x + 5, y + 3), f'{i + 1:02d}', font=fonte(28), fill=(255, 210, 31))
        d.text((x + 4, y + H + 2), nome[:22], font=fonte(13), fill='white')
        d.text((x + 4, y + H + 20), f'{int(t0) // 60}:{int(t0) % 60:02d}  ({dur:.1f}s)', font=fonte(13), fill=(180, 180, 180))
        t0 += dur
    img.save(destino, quality=88)


def main():
    if 'tiras' in sys.argv:
        return tiras()
    nome = 'pecas-max' if MAX else 'pecas'
    pasta = SAIDA / nome
    pasta.mkdir(parents=True, exist_ok=True)
    so = {int(x) for x in sys.argv[1:] if x.isdigit()}
    arqs = []
    for i, (bruto, tomadas, peca) in enumerate(PECAS, 1):
        arq = pasta / f'{i:02d}-{slug(peca)}.mp4'
        if not so or i in so:
            render(bruto, tomadas, arq)
            print(f'{i:02d} {peca}', flush=True)
        arqs.append(arq)
    lista = pasta / 'lista.txt'
    lista.write_text(''.join(f"file '{a.as_posix()}'\n" for a in arqs), encoding='utf-8')
    inteiro = SAIDA / f'{nome}.mp4'
    ff('-f', 'concat', '-safe', 0, '-i', lista, '-c', 'copy', '-movflags', '+faststart', inteiro)
    lista.unlink()
    if not MAX:
        ff('-i', inteiro, '-vf', 'scale=540:960', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', 26,
           '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', SAIDA / f'{nome}-leve.mp4')
    indice(arqs, SAIDA / 'indice.jpg')
    print(f'{len(PECAS)} peças, {duracao(inteiro):.1f} s -> {inteiro}')


if __name__ == '__main__':
    main()
