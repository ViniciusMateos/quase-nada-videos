"""Baixa vídeos de referência a partir dos links (passo "trava o seu estilo").

Uso:
    python baixar_referencias.py <estilo> <link> [<link> ...]

Grava em `02-referencias/<estilo>/` e anota cada link em `links.md` (de onde
veio cada referência, pra folha de estilo citar). YouTube, TikTok, Shorts e
afins vão pelo yt-dlp. Instagram NÃO vai: o yt-dlp pede login até pra reel
público. Esses ficam listados em `pendentes-ig.txt` pra baixar pelo
Playwright deslogado (ver skill editar-video, "Estilo por link").

Depois: `analisar_referencia.py 02-referencias/<estilo>` e a folha de estilo.
"""
import subprocess
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
YTDLP = 'yt-dlp'


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    estilo, links = sys.argv[1], sys.argv[2:]
    pasta = RAIZ / '02-referencias' / estilo
    pasta.mkdir(parents=True, exist_ok=True)
    registro = pasta / 'links.md'
    if not registro.exists():
        registro.write_text(f'# Referências de `{estilo}`\n\n| arquivo | link | baixado em |\n|---|---|---|\n', encoding='utf-8')
    pendentes = []
    for link in links:
        if 'instagram.com' in link:
            pendentes.append(link)
            print(f'[ig] {link}: fica pro Playwright deslogado (yt-dlp pede login)')
            continue
        modelo = str(pasta / '%(extractor_key)s-%(id)s.%(ext)s')
        p = subprocess.run([YTDLP, '--no-playlist', '-f', 'bv*[height<=1920]+ba/b', '--merge-output-format', 'mp4',
                            '--print', 'after_move:filepath', '-o', modelo, link], capture_output=True, text=True)
        if p.returncode:
            print(f'[falhou] {link}: {p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "sem detalhe"}')
            pendentes.append(link)
            continue
        arq = Path(p.stdout.strip().splitlines()[-1])
        with registro.open('a', encoding='utf-8') as f:
            f.write(f'| {arq.name} | {link} | {date.today().isoformat()} |\n')
        print(f'[ok] {arq.name}')
    if pendentes:
        with (pasta / 'pendentes-ig.txt').open('a', encoding='utf-8') as f:
            f.write('\n'.join(pendentes) + '\n')
        print(f'{len(pendentes)} link(s) em {pasta / "pendentes-ig.txt"}')


if __name__ == '__main__':
    main()
