"""Mede o estilo de edição de vídeos de referência.

Uso:
    python analisar_referencia.py <pasta-do-estilo> [--refazer]

Para cada vídeo da pasta grava `analise/<video>.json` (métricas + linha do tempo
de eventos) e `analise/<video>-planos.jpg` (um quadro por plano, pra revisão
visual). No fim agrega tudo em `<pasta>/estilo.json` (mediana entre vídeos).

O que é medido (tudo local, CPU):
- cortes (PySceneDetect adaptativo) e duração dos planos
- áudio: BPM, batidas, % de cortes na batida, duração do plano em batidas,
  se corta mais rápido quando a música sobe
- flashes (pico de luminância), zoom/giro/tremida (ORB + afim parcial),
  desfoque de movimento, barras pretas (formato da janela), cor e P&B,
  planos repetidos (stutter)
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

VIDEO_EXT = {'.mp4', '.mov', '.m4v', '.webm', '.mkv'}
LARG = 160          # largura usada nas métricas por quadro
LARG_ORB = 320      # largura usada no rastreio de movimento
TOL_BATIDA = 0.07   # segundos de tolerância pra "corte na batida"
NOMES_COR = ['vermelho', 'laranja', 'amarelo', 'verde', 'verde', 'ciano',
             'azul', 'azul', 'roxo', 'magenta']


def _seg(tc):
    return float(tc.seconds) if hasattr(tc, 'seconds') else float(tc.get_seconds())


def sondar(path):
    out = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries',
         'stream=codec_type,width,height,r_frame_rate:format=duration',
         '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    info = json.loads(out.stdout)
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    num, den = v['r_frame_rate'].split('/')
    return {
        'width': int(v['width']), 'height': int(v['height']),
        'fps': round(float(num) / float(den), 3),
        'duration_s': round(float(info['format']['duration']), 3),
        'has_audio': any(s['codec_type'] == 'audio' for s in info['streams']),
    }


def detectar_cortes(path):
    from scenedetect import AdaptiveDetector, detect
    cenas = detect(str(path), AdaptiveDetector(min_scene_len=3))
    return [round(_seg(c[0]), 3) for c in cenas[1:]]


def dhash(gray):
    p = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (p[:, 1:] > p[:, :-1]).flatten()
    return int(''.join('1' if b else '0' for b in bits), 2)


def barras(gray):
    """Tamanho das barras pretas (topo, baixo, esq, dir) em fração do quadro."""
    h, w = gray.shape
    linhas = gray.mean(axis=1) < 16
    colunas = gray.mean(axis=0) < 16

    def corrida(mask):
        n = 0
        for m in mask:
            if not m:
                break
            n += 1
        return n
    t, b = corrida(linhas), corrida(linhas[::-1])
    l, r = corrida(colunas), corrida(colunas[::-1])
    if t + b >= h - 2 or l + r >= w - 2:   # quadro todo preto
        return 0.0, 0.0, 0.0, 0.0
    return t / h, b / h, l / w, r / w


def passar_quadros(path):
    cap = cv2.VideoCapture(str(path))
    orb = cv2.ORB_create(400)
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    luma, sat, blur, hashes, mono, janela = [], [], [], [], [], []
    hue_hist = np.zeros(10)
    mov = []          # (indice, log_escala, rotacao_graus, translacao_px, inliers)
    prev = None
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        h, w = fr.shape[:2]
        small = cv2.resize(fr, (LARG, max(2, int(h * LARG / w))), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        t, b, l, r = barras(gray)
        gh, gw = gray.shape
        y0, y1 = int(t * gh), gh - int(b * gh)
        x0, x1 = int(l * gw), gw - int(r * gw)
        conteudo = small[y0:y1, x0:x1]
        cg = gray[y0:y1, x0:x1]
        hsv = cv2.cvtColor(conteudo, cv2.COLOR_BGR2HSV)
        s_mean = float(hsv[..., 1].mean())
        luma.append(float(gray.mean()))
        sat.append(s_mean)
        blur.append(float(cv2.Laplacian(cg, cv2.CV_64F).var()))
        hashes.append(dhash(cg))
        mono.append(s_mean < 22)
        cw, ch = (x1 - x0), (y1 - y0)
        janela.append(cw / ch if ch else 0)  # aspecto do conteúdo visível (sem as barras)
        vivos = (hsv[..., 1] > 60) & (hsv[..., 2] > 40)
        if vivos.any():
            bins = (hsv[..., 0][vivos].astype(int) * 10) // 180
            hue_hist += np.bincount(bins, minlength=10)[:10]
        if i % 2 == 0:
            g2 = cv2.cvtColor(cv2.resize(fr, (LARG_ORB, max(2, int(h * LARG_ORB / w)))), cv2.COLOR_BGR2GRAY)
            kp, de = orb.detectAndCompute(g2, None)
            if prev is not None and de is not None and prev[1] is not None and len(kp) > 20:
                m = bf.match(prev[1], de)
                if len(m) >= 15:
                    p1 = np.float32([prev[0][x.queryIdx].pt for x in m])
                    p2 = np.float32([kp[x.trainIdx].pt for x in m])
                    M, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=3)
                    if M is not None and inl is not None and inl.sum() >= 15:
                        s = math.hypot(M[0, 0], M[1, 0])
                        rot = math.degrees(math.atan2(M[1, 0], M[0, 0]))
                        tr = math.hypot(M[0, 2], M[1, 2])
                        mov.append((i, math.log(max(s, 1e-6)), rot, tr, int(inl.sum())))
            prev = (kp, de)
        i += 1
    cap.release()
    return {
        'n': i, 'luma': np.array(luma), 'sat': np.array(sat), 'blur': np.array(blur),
        'hash': hashes, 'mono': np.array(mono), 'janela': np.array(janela),
        'hue_hist': hue_hist, 'mov': mov,
    }


def detectar_flashes(luma, fps):
    if len(luma) < 9:
        return []
    k = 9
    pad = np.pad(luma, k // 2, mode='edge')
    base = np.array([np.median(pad[j:j + k]) for j in range(len(luma))])
    pico = (luma - base) > 35
    eventos, j = [], 0
    while j < len(pico):
        if pico[j]:
            ini = j
            while j < len(pico) and pico[j]:
                j += 1
            if j - ini <= 6:
                eventos.append(round(ini / fps, 3))
        j += 1
    return eventos


def eventos_movimento(mov, fps, cortes):
    """Zoom, giro e tremida a partir dos pares ORB (pares que cruzam corte saem)."""
    corte_q = [int(c * fps) for c in cortes]

    def cruza(idx):
        return any(idx - 2 < c <= idx for c in corte_q)
    pares = [m for m in mov if not cruza(m[0])]
    zooms, giros = [], []
    janela_q = max(2, int(0.4 * fps))
    for a in range(len(pares)):
        ini = pares[a][0]
        bloco = [p for p in pares[a:a + janela_q] if p[0] - ini <= janela_q]
        esc = sum(p[1] for p in bloco)
        rot = sum(p[2] for p in bloco)
        t = round(ini / fps, 3)
        if abs(esc) > math.log(1.06) and (not zooms or t - zooms[-1]['t'] > 0.5):
            zooms.append({'t': t, 'dir': 'in' if esc > 0 else 'out', 'escala': round(math.exp(esc), 3)})
        if abs(rot) > 5 and (not giros or t - giros[-1]['t'] > 0.5):
            giros.append({'t': t, 'graus': round(rot, 1)})
    trans = [p[3] for p in pares]
    return zooms, giros, (float(np.median(trans)) if trans else 0.0), (float(np.percentile(trans, 90)) if trans else 0.0)


def analisar_audio(path, dur, cortes):
    import librosa
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / 'a.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-ac', '1', '-ar', '22050', str(wav)], check=True)
        y, sr = librosa.load(str(wav), sr=22050)
    if len(y) < sr:
        return None
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units='time')
    bpm = float(np.atleast_1d(tempo)[0])
    rms = librosa.feature.rms(y=y)[0]
    rt = librosa.times_like(rms, sr=sr)
    onsets = librosa.onset.onset_detect(y=y, sr=sr, units='time')
    periodo = 60.0 / bpm if bpm > 0 else 0.5

    def frac_perto(evs, alvos):
        if not evs or len(alvos) == 0:
            return None
        alvos = np.asarray(alvos)
        return round(float(np.mean([np.min(np.abs(alvos - e)) <= TOL_BATIDA for e in evs])), 3)

    na_batida = frac_perto(cortes, beats)
    no_ataque = frac_perto(cortes, onsets)
    acaso = round(min(1.0, 2 * TOL_BATIDA / periodo), 3)
    bordas = [0.0] + cortes + [dur]
    planos_batidas = [(b - a) / periodo for a, b in zip(bordas, bordas[1:]) if b - a > 0.05]
    # energia da música x ritmo de corte, em blocos de 1 s (correlação de Spearman)
    n = int(dur)
    corr = None
    if n >= 8:
        cps = np.array([sum(1 for c in cortes if k <= c < k + 1) for k in range(n)], float)
        en = np.array([rms[(rt >= k) & (rt < k + 1)].mean() if ((rt >= k) & (rt < k + 1)).any() else 0 for k in range(n)])
        if cps.std() > 0 and en.std() > 0:
            ra = np.argsort(np.argsort(cps)); rb = np.argsort(np.argsort(en))
            corr = round(float(np.corrcoef(ra, rb)[0, 1]), 3)
    return {
        'bpm': round(bpm, 1),
        'beat_period_s': round(periodo, 3),
        'cut_on_beat_ratio': na_batida,
        'cut_on_onset_ratio': no_ataque,
        'random_baseline_ratio': acaso,
        'shot_len_beats': {
            'median': round(float(np.median(planos_batidas)), 2) if planos_batidas else None,
            'p10': round(float(np.percentile(planos_batidas, 10)), 2) if planos_batidas else None,
            'p90': round(float(np.percentile(planos_batidas, 90)), 2) if planos_batidas else None,
        },
        'cuts_follow_energy_spearman': corr,
        'beats_s': [round(float(b), 3) for b in beats],
    }


def classificar_janela(asp):
    """asp = largura/altura do conteúdo visível."""
    if asp <= 0:
        return 'preto'
    alvos = {'9:16': 9 / 16, '4:5': 4 / 5, '1:1': 1.0, '4:3': 4 / 3, '16:9': 16 / 9, '2.35:1': 2.35}
    return min(alvos, key=lambda k: abs(math.log(asp / alvos[k])))


def folha_planos(path, cortes, fps, n_quadros, marcas, destino):
    cap = cv2.VideoCapture(str(path))
    bordas = [0.0] + cortes + [n_quadros / fps]
    thumbs = []
    for k, (a, b) in enumerate(zip(bordas, bordas[1:])):
        if k >= 64:
            break
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((a + b) / 2 * fps))
        ok, fr = cap.read()
        if not ok:
            continue
        h, w = fr.shape[:2]
        th = cv2.resize(fr, (120, int(h * 120 / w)), interpolation=cv2.INTER_AREA)
        cel = np.zeros((214, 120, 3), np.uint8)
        y = max(0, (190 - th.shape[0]) // 2)
        cel[y:y + min(190, th.shape[0]), :] = th[:190]
        rot = f'#{k + 1} {b - a:.2f}s {marcas.get(k, "")}'
        cv2.putText(cel, rot, (3, 208), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (255, 255, 255), 1, cv2.LINE_AA)
        thumbs.append(cel)
    cap.release()
    if not thumbs:
        return
    cols = 8
    while len(thumbs) % cols:
        thumbs.append(np.zeros_like(thumbs[0]))
    linhas = [np.hstack(thumbs[i:i + cols]) for i in range(0, len(thumbs), cols)]
    cv2.imwrite(str(destino), np.vstack(linhas), [cv2.IMWRITE_JPEG_QUALITY, 80])


def analisar(path, pasta_saida):
    meta = sondar(path)
    fps, dur = meta['fps'], meta['duration_s']
    cortes = detectar_cortes(path)
    q = passar_quadros(path)
    flashes = detectar_flashes(q['luma'], fps)
    zooms, giros, trans_med, trans_p90 = eventos_movimento(q['mov'], fps, cortes)
    bordas = [0.0] + cortes + [dur]
    planos = [b - a for a, b in zip(bordas, bordas[1:])]
    # planos repetidos: hash do quadro do meio igual a um plano anterior não vizinho
    meios = [q['hash'][min(q['n'] - 1, int((a + b) / 2 * fps))] for a, b in zip(bordas, bordas[1:])]
    repetidos = [k for k in range(len(meios))
                 if any(bin(meios[k] ^ meios[j]).count('1') <= 5 for j in range(max(0, k - 40), k - 1))]
    janelas = [classificar_janela(a) for a in q['janela'][::max(1, int(fps // 2))]]
    dist_janela = {k: round(janelas.count(k) / len(janelas), 3) for k in sorted(set(janelas))} if janelas else {}
    borrado = float(np.mean(q['blur'] < 40))
    hh = q['hue_hist'] / q['hue_hist'].sum() if q['hue_hist'].sum() else q['hue_hist']
    top_cores = [NOMES_COR[k] for k in np.argsort(hh)[::-1][:2]] if hh.sum() else []
    marcas = {}
    for k, (a, b) in enumerate(zip(bordas, bordas[1:])):
        tags = []
        if any(a <= f < b for f in flashes):
            tags.append('F')
        if any(a <= z['t'] < b for z in zooms):
            tags.append('Z')
        if k in repetidos:
            tags.append('R')
        marcas[k] = ''.join(tags)
    audio = analisar_audio(path, dur, cortes) if meta['has_audio'] else None
    res = {
        'video': path.name,
        'meta': meta,
        'pacing': {
            'cuts': len(cortes),
            'cuts_per_min': round(len(cortes) / dur * 60, 1),
            'shot_len_s': {
                'median': round(float(np.median(planos)), 3),
                'p10': round(float(np.percentile(planos, 10)), 3),
                'p90': round(float(np.percentile(planos, 90)), 3),
            },
            'first_3s_cuts': sum(1 for c in cortes if c < 3),
            'pacing_curve_5s': [sum(1 for c in cortes if k <= c < k + 5) for k in range(0, int(dur), 5)],
            'repeated_shots': len(repetidos),
        },
        'effects': {
            'flashes_per_min': round(len(flashes) / dur * 60, 1),
            'zooms_per_min': round(len(zooms) / dur * 60, 1),
            'zoom_in_ratio': round(sum(z['dir'] == 'in' for z in zooms) / len(zooms), 2) if zooms else None,
            'rotations_per_min': round(len(giros) / dur * 60, 1),
            'camera_motion_px_median': round(trans_med, 2),
            'camera_motion_px_p90': round(trans_p90, 2),
            'motion_blur_ratio': round(borrado, 3),
        },
        'framing': {'content_aspect_dist': dist_janela},
        'color': {
            'luma_mean': round(float(q['luma'].mean()), 1),
            'luma_std_between_frames': round(float(q['luma'].std()), 1),
            'saturation_mean': round(float(q['sat'].mean()), 1),
            'bw_ratio': round(float(q['mono'].mean()), 3),
            'dominant_hues': top_cores,
        },
        'audio': {k: v for k, v in (audio or {}).items() if k != 'beats_s'} or None,
        'timeline': {
            'cuts_s': cortes,
            'flashes_s': flashes,
            'zooms': zooms,
            'rotations': giros,
            'repeated_shot_idx': repetidos,
            'beats_s': (audio or {}).get('beats_s', []),
        },
    }
    pasta_saida.mkdir(parents=True, exist_ok=True)
    (pasta_saida / f'{path.stem}.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    folha_planos(path, cortes, fps, q['n'], marcas, pasta_saida / f'{path.stem}-planos.jpg')
    return res


def mediana(vals):
    vals = [v for v in vals if v is not None]
    return round(float(np.median(vals)), 3) if vals else None


def agregar(resultados, pasta):
    def col(f):
        return [f(r) for r in resultados]
    aud = [r for r in resultados if r['audio']]
    estilo = {
        'profile_version': '1.0',
        'source': {'refs': col(lambda r: r['video']), 'aggregation': 'median'},
        'pacing': {
            'cuts_per_min': mediana(col(lambda r: r['pacing']['cuts_per_min'])),
            'shot_len_s': {k: mediana(col(lambda r, k=k: r['pacing']['shot_len_s'][k])) for k in ('median', 'p10', 'p90')},
            'first_3s_cuts': mediana(col(lambda r: r['pacing']['first_3s_cuts'])),
            'repeated_shots_per_video': mediana(col(lambda r: r['pacing']['repeated_shots'])),
        },
        'effects': {k: mediana(col(lambda r, k=k: r['effects'][k])) for k in resultados[0]['effects']},
        'color': {
            'luma_mean': mediana(col(lambda r: r['color']['luma_mean'])),
            'saturation_mean': mediana(col(lambda r: r['color']['saturation_mean'])),
            'bw_ratio': mediana(col(lambda r: r['color']['bw_ratio'])),
            'videos_mostly_bw': sum(r['color']['bw_ratio'] > 0.6 for r in resultados),
        },
        'framing': {
            'videos_with_letterbox': sum(1 for r in resultados
                                         if max(r['framing']['content_aspect_dist'], key=r['framing']['content_aspect_dist'].get, default='9:16') != '9:16'),
        },
        'audio': {
            'bpm': mediana([r['audio']['bpm'] for r in aud]),
            'cut_on_beat_ratio': mediana([r['audio']['cut_on_beat_ratio'] for r in aud]),
            'random_baseline_ratio': mediana([r['audio']['random_baseline_ratio'] for r in aud]),
            'shot_len_beats_median': mediana([r['audio']['shot_len_beats']['median'] for r in aud]),
            'cuts_follow_energy_spearman': mediana([r['audio']['cuts_follow_energy_spearman'] for r in aud]),
        },
        'per_video': [{
            'video': r['video'],
            'dur_s': r['meta']['duration_s'],
            'cuts_per_min': r['pacing']['cuts_per_min'],
            'shot_median_s': r['pacing']['shot_len_s']['median'],
            'bpm': (r['audio'] or {}).get('bpm'),
            'shot_len_beats': ((r['audio'] or {}).get('shot_len_beats') or {}).get('median'),
            'cut_on_beat': (r['audio'] or {}).get('cut_on_beat_ratio'),
            'flashes_per_min': r['effects']['flashes_per_min'],
            'zooms_per_min': r['effects']['zooms_per_min'],
            'blur': r['effects']['motion_blur_ratio'],
            'bw': r['color']['bw_ratio'],
            'janela': r['framing']['content_aspect_dist'],
            'repetidos': r['pacing']['repeated_shots'],
        } for r in resultados],
    }
    (pasta / 'estilo.json').write_text(json.dumps(estilo, ensure_ascii=False, indent=1), encoding='utf-8')
    return estilo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pasta')
    ap.add_argument('--refazer', action='store_true')
    a = ap.parse_args()
    pasta = Path(a.pasta)
    saida = pasta / 'analise'
    resultados = []
    for v in sorted(p for p in pasta.iterdir() if p.suffix.lower() in VIDEO_EXT):
        cache = saida / f'{v.stem}.json'
        if cache.exists() and not a.refazer:
            resultados.append(json.loads(cache.read_text(encoding='utf-8')))
            print(f'[cache] {v.name}')
            continue
        print(f'[analisando] {v.name}', flush=True)
        try:
            resultados.append(analisar(v, saida))
        except Exception as e:  # um vídeo ruim não derruba o lote
            print(f'  ERRO: {e}', file=sys.stderr)
    if resultados:
        agregar(resultados, pasta)
        print(f'estilo.json gravado com {len(resultados)} vídeos')


if __name__ == '__main__':
    main()
