"""Inventário dos brutos: o que tem em cada clipe e onde estão os melhores momentos.

Uso:
    python analisar_brutos.py <pasta-dos-brutos> <pasta-de-trabalho>

Para cada clipe grava `<trabalho>/brutos/<clipe>.json` (nota por segundo:
nitidez, exposição, tremida) e `<clipe>-folha.jpg` (1 quadro por trecho, com o
tempo e a nota, pro Claude escolher momentos olhando). No fim grava
`<trabalho>/brutos.json` com o resumo de todos.

Avisa o que precisa de cuidado no render: HDR do iPhone (HLG/PQ → precisa
converter pra SDR), câmera lenta (fps alto) e vídeo girado.
"""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

VIDEO_EXT = {'.mp4', '.mov', '.m4v', '.mkv', '.webm'}
AMOSTRAS_POR_S = 4
LARG = 320
HDR_TRANSFER = {'arib-std-b67': 'HLG', 'smpte2084': 'PQ'}


def sondar(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)],
                         capture_output=True, text=True, check=True)
    info = json.loads(out.stdout)
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    num, den = (v.get('avg_frame_rate') or v['r_frame_rate']).split('/')
    fps = float(num) / float(den) if float(den) else 0
    rot = 0
    for sd in v.get('side_data_list', []):
        if 'rotation' in sd:
            rot = int(sd['rotation'])
    rot = int(v.get('tags', {}).get('rotate', rot))
    w, h = int(v['width']), int(v['height'])
    if abs(rot) in (90, 270):
        w, h = h, w
    return {
        'width': w, 'height': h, 'rotation': rot,
        'orientacao': 'vertical' if h > w else ('horizontal' if w > h else 'quadrado'),
        'fps': round(fps, 2),
        'camera_lenta': fps >= 50,
        'codec': v['codec_name'],
        'hdr': HDR_TRANSFER.get(v.get('color_transfer', ''), None),
        'duration_s': round(float(info['format']['duration']), 3),
        'audio': any(s['codec_type'] == 'audio' for s in info['streams']),
        # canal de transparência (ex.: motion do HyperFrames em MOV ProRes 4444)
        'alfa': v.get('pix_fmt', '').startswith(('yuva', 'rgba', 'bgra', 'argb', 'abgr', 'gbrap', 'ya')),
    }


def filtro_sdr(meta):
    if not meta['hdr']:
        return ''
    return ('zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,'
            'tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,')


def amostrar(path, meta):
    """Lê quadros a 4/s em 320px via ffmpeg (decodifica rápido e já corrige HDR/rotação)."""
    h = int(round(meta['height'] * LARG / meta['width'] / 2) * 2)
    vf = f"{filtro_sdr(meta)}fps={AMOSTRAS_POR_S},scale={LARG}:{h}"
    proc = subprocess.run(['ffmpeg', '-v', 'error', '-hwaccel', 'auto', '-i', str(path), '-vf', vf,
                           '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True, check=True)
    n = len(proc.stdout) // (LARG * h * 3)
    return np.frombuffer(proc.stdout[:n * LARG * h * 3], np.uint8).reshape(n, h, LARG, 3)


def notas(quadros):
    nit, lum, mov = [], [], []
    ant = None
    for q in quadros:
        g = cv2.cvtColor(q, cv2.COLOR_BGR2GRAY)
        nit.append(cv2.Laplacian(g, cv2.CV_64F).var())
        lum.append(g.mean())
        mov.append(0.0 if ant is None else float(np.abs(g.astype(int) - ant).mean()))
        ant = g.astype(int)
    nit, lum, mov = map(np.array, (nit, lum, mov))
    # nitidez relativa ao próprio clipe (celular em show varia muito), exposição boa entre 35 e 200
    n_rel = np.clip(nit / (np.percentile(nit, 90) or 1), 0, 1)
    expo = np.clip(1 - np.abs(lum - 110) / 110, 0, 1)
    tremida = np.clip(mov / 40, 0, 1)
    nota = n_rel * 0.5 + expo * 0.3 + (1 - tremida) * 0.2
    return nit, lum, mov, nota


def folha(quadros, nota_s, destino, max_cels=48):
    passo = max(1, int(np.ceil(len(quadros) / max_cels)))
    cels = []
    for i in range(0, len(quadros), passo):
        q = quadros[i]
        th = cv2.resize(q, (150, int(q.shape[0] * 150 / q.shape[1])), interpolation=cv2.INTER_AREA)[:240]
        alt = th.shape[0] + 22
        cel = np.zeros((alt, 150, 3), np.uint8)
        cel[:th.shape[0]] = th
        t = i / AMOSTRAS_POR_S
        s = nota_s[min(len(nota_s) - 1, int(t))]
        cor = (80, 220, 80) if s >= 0.66 else ((80, 200, 230) if s >= 0.45 else (80, 80, 230))
        cv2.circle(cel, (9, alt - 9), 5, cor, -1)
        cv2.putText(cel, f'{int(t // 60)}:{t % 60:04.1f}', (20, alt - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        cels.append(cel)
    while len(cels) % 8:
        cels.append(np.zeros_like(cels[0]))
    cv2.imwrite(str(destino), np.vstack([np.hstack(cels[i:i + 8]) for i in range(0, len(cels), 8)]),
                [cv2.IMWRITE_JPEG_QUALITY, 80])


def analisar(path, saida):
    meta = sondar(path)
    quadros = amostrar(path, meta)
    nit, lum, mov, nota = notas(quadros)
    seg = int(np.ceil(len(quadros) / AMOSTRAS_POR_S))
    nota_s = [round(float(nota[k * AMOSTRAS_POR_S:(k + 1) * AMOSTRAS_POR_S].mean()), 3) for k in range(seg)]
    # trechos bons: segundos seguidos com nota >= 0,6
    trechos, ini = [], None
    for k, s in enumerate(nota_s + [0]):
        if s >= 0.6 and ini is None:
            ini = k
        elif s < 0.6 and ini is not None:
            if k - ini >= 1:
                trechos.append({'ini': ini, 'fim': k, 'nota': round(float(np.mean(nota_s[ini:k])), 3)})
            ini = None
    res = {
        'clipe': path.name, 'meta': meta,
        'nota_por_segundo': nota_s,
        'trechos_bons': sorted(trechos, key=lambda x: -x['nota']),
        'luz_media': round(float(lum.mean()), 1),
        'tremida_media': round(float(mov.mean()), 2),
    }
    (saida / f'{path.stem}.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    folha(quadros, nota_s, saida / f'{path.stem}-folha.jpg')
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('brutos')
    ap.add_argument('trabalho')
    a = ap.parse_args()
    saida = Path(a.trabalho) / 'brutos'
    saida.mkdir(parents=True, exist_ok=True)
    resumo = []
    clipes = [p for p in Path(a.brutos).iterdir()
              if p.suffix.lower() in VIDEO_EXT and not p.stem.lower().startswith('musica')]
    for v in sorted(clipes):
        print(f'[analisando] {v.name}', flush=True)
        r = analisar(v, saida)
        m = r['meta']
        avisos = [x for x in (m['hdr'] and f"HDR {m['hdr']}", m['camera_lenta'] and f"{m['fps']} fps", m['rotation'] and f"girado {m['rotation']}") if x]
        resumo.append({'clipe': v.name, 'dur_s': m['duration_s'], 'orientacao': m['orientacao'],
                       'fps': m['fps'], 'avisos': avisos,
                       'segundos_bons': sum(t['fim'] - t['ini'] for t in r['trechos_bons'])})
    (Path(a.trabalho) / 'brutos.json').write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding='utf-8')
    for r in resumo:
        print(f"{r['clipe']}: {r['dur_s']}s {r['orientacao']} {r['fps']}fps bons={r['segundos_bons']}s {' '.join(r['avisos'])}")


if __name__ == '__main__':
    main()
