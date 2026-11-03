"""Mapa da música pro modo `show`: a grade em que a montagem vai encaixar.

Uso:
    python analisar_musica.py <musica> <saida.json> [--png mapa.png]

Grava BPM, batidas, primeiros tempos (compassos de 4), energia por batida,
seções (com nível calmo/médio/forte), ataques fortes (bons pra flash/zoom) e
subidas de energia (bons pra entrar a parte mais acelerada).
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import cv2
import librosa
import numpy as np


def carregar(path):
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / 'm.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-ac', '1', '-ar', '22050', str(wav)], check=True)
        return librosa.load(str(wav), sr=22050)


def analisar(path):
    y, sr = carregar(path)
    dur = len(y) / sr
    oenv = librosa.onset.onset_strength(y=y, sr=sr)
    tempo, beat_f = librosa.beat.beat_track(onset_envelope=oenv, sr=sr)
    bpm = float(np.atleast_1d(tempo)[0])
    beats = librosa.frames_to_time(beat_f, sr=sr)
    # primeiro tempo do compasso: a fase (0..3) com mais ataque acumulado
    fase = int(np.argmax([oenv[beat_f[p::4]].sum() for p in range(4)])) if len(beat_f) >= 8 else 0
    downbeats = beats[fase::4]

    rms = librosa.feature.rms(y=y)[0]
    # sync gera len(batidas)+1 blocos (o 1º é antes da 1ª batida); [1:] = bloco que começa em cada batida
    rms_b = librosa.util.sync(rms[np.newaxis], beat_f, aggregate=np.mean)[0][1:] if len(beat_f) else rms
    energia = (rms_b - rms_b.min()) / (np.ptp(rms_b) or 1)

    # seções: agrupamento por similaridade de timbre/harmonia, ~1 seção a cada 16 s
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    feats = librosa.util.sync(np.vstack([librosa.util.normalize(chroma), librosa.util.normalize(mfcc)]), beat_f)
    k = int(np.clip(round(dur / 16), 2, 12))
    limites_b = librosa.segment.agglomerative(feats, k) if feats.shape[1] > k else np.array([0])
    tempos_b = np.concatenate([[0.0], librosa.frames_to_time(beat_f, sr=sr), [dur]])
    bordas = sorted(set([0.0] + [float(tempos_b[min(i, len(tempos_b) - 1)]) for i in limites_b] + [dur]))
    q = np.quantile(energia, [0.33, 0.66]) if len(energia) > 3 else [0.33, 0.66]
    secoes = []
    for a, b in zip(bordas, bordas[1:]):
        if b - a < 1:
            continue
        sel = (beats >= a) & (beats < b)
        e = float(energia[sel[:len(energia)]].mean()) if sel[:len(energia)].any() else 0.0
        nivel = 'calmo' if e < q[0] else ('medio' if e < q[1] else 'forte')
        secoes.append({'ini': round(a, 3), 'fim': round(b, 3), 'energia': round(e, 3), 'nivel': nivel})

    # ataques fortes: picos de onset acima do p95, separados por pelo menos 1 batida
    picos = librosa.util.peak_pick(oenv, pre_max=3, post_max=3, pre_avg=10, post_avg=10, delta=0.5, wait=int(sr / 512 * 60 / max(bpm, 1)))
    lim = np.percentile(oenv, 95)
    ataques = [round(float(t), 3) for t in librosa.frames_to_time(picos[oenv[picos] >= lim], sr=sr)]

    # subidas: energia por compasso que pula mais de 0,25 (normalizada)
    subidas = []
    for i in range(4, len(energia), 4):
        antes, depois = energia[i - 4:i].mean(), energia[i:i + 4].mean()
        if depois - antes > 0.25 and i < len(beats):
            subidas.append({'t': round(float(beats[i]), 3), 'salto': round(float(depois - antes), 3)})

    return {
        'arquivo': Path(path).name,
        'duracao_s': round(dur, 3),
        'bpm': round(bpm, 1),
        'periodo_batida_s': round(60 / bpm, 3) if bpm else None,
        'batidas_s': [round(float(b), 3) for b in beats],
        'primeiros_tempos_s': [round(float(b), 3) for b in downbeats],
        'energia_por_batida': [round(float(e), 3) for e in energia],
        'secoes': secoes,
        'ataques_fortes_s': ataques,
        'subidas_s': subidas,
    }


def desenhar(m, destino, largura=1600, altura=260):
    img = np.full((altura, largura, 3), 24, np.uint8)
    dur = m['duracao_s']
    x = lambda t: int(t / dur * (largura - 1))
    cores = {'calmo': (120, 90, 40), 'medio': (40, 120, 160), 'forte': (40, 60, 200)}
    for s in m['secoes']:
        cv2.rectangle(img, (x(s['ini']), 0), (x(s['fim']), 40), cores[s['nivel']], -1)
        cv2.putText(img, s['nivel'], (x(s['ini']) + 4, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    for b in m['batidas_s']:
        cv2.line(img, (x(b), 60), (x(b), 70), (90, 90, 90), 1)
    for b in m['primeiros_tempos_s']:
        cv2.line(img, (x(b), 55), (x(b), 75), (220, 220, 220), 1)
    pts = [(x(t), altura - 20 - int(e * (altura - 110))) for t, e in zip(m['batidas_s'], m['energia_por_batida'])]
    if len(pts) > 1:
        cv2.polylines(img, [np.array(pts, np.int32)], False, (80, 200, 255), 2, cv2.LINE_AA)
    for t in m['ataques_fortes_s']:
        cv2.circle(img, (x(t), altura - 12), 3, (255, 255, 255), -1)
    for s in m['subidas_s']:
        cv2.line(img, (x(s['t']), 45), (x(s['t']), altura), (60, 220, 60), 1)
    for seg in range(0, int(dur) + 1, 10):
        cv2.putText(img, f'{seg}s', (x(seg) + 2, altura - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (160, 160, 160), 1, cv2.LINE_AA)
    cv2.imwrite(str(destino), img)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('musica')
    ap.add_argument('saida')
    ap.add_argument('--png')
    a = ap.parse_args()
    m = analisar(a.musica)
    Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.saida).write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding='utf-8')
    if a.png:
        desenhar(m, a.png)
    print(f"{m['arquivo']}: {m['duracao_s']}s, {m['bpm']} BPM, {len(m['secoes'])} secoes, "
          f"{len(m['ataques_fortes_s'])} ataques fortes, {len(m['subidas_s'])} subidas")


if __name__ == '__main__':
    main()
