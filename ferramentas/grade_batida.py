"""Grade de tempo FIXA da música, medida na bateria (é nela que os cortes encaixam).

Uso:
    python grade_batida.py <musica> <saida.json>

O beat_track do librosa (analisar_musica.py) deriva e atrasa ~65 ms; música
de estúdio tem clique fixo, então aqui se ajusta período + fase constantes nos
ataques percussivos da faixa inteira. Grava a colcheia, a fase, qual paridade
de colcheia é a semínima (o pulso que se sente) e o desvio local por trecho.

O tempo 1 do compasso NÃO sai daqui com confiança: confirme pela letra (frase
que cai nele, "me sinto" etc.) e pelas fronteiras de seção.
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np

SR, H = 22050, 128


def media_na_grade(env, g, fr):
    i = np.round(g / fr).astype(int)
    i = i[(i > 0) & (i < len(env) - 1)]
    return float(np.maximum(np.maximum(env[i], env[i - 1]), env[i + 1]).mean())


def main():
    musica, saida = sys.argv[1], Path(sys.argv[2])
    y, _ = librosa.load(musica, sr=SR)
    dur = len(y) / SR
    _, yp = librosa.effects.hpss(y, margin=2.0)
    env = librosa.onset.onset_strength(y=yp, sr=SR, hop_length=H)
    env /= env.max()
    fr = H / SR
    t0, t1 = min(8.0, dur * 0.05), dur - min(3.0, dur * 0.02)
    # chute do período pelo librosa (colcheia entre 100 e 200 BPM), depois busca fina
    tempo = float(np.atleast_1d(librosa.feature.tempo(onset_envelope=env, sr=SR, hop_length=H))[0])
    while tempo < 100:
        tempo *= 2
    while tempo > 200:
        tempo /= 2
    p0 = 60 / tempo
    melhor = (0, p0, 0)
    for P in np.arange(p0 * 0.97, p0 * 1.03, 0.0002):
        for ph in np.arange(0, P, 0.004):
            g = np.arange(ph, t1, P)
            s = media_na_grade(env, g[g >= t0], fr)
            if s > melhor[0]:
                melhor = (s, P, ph)
    _, P, ph = melhor
    for P2 in np.arange(P - 0.0004, P + 0.0004, 0.00002):
        for ph2 in np.arange(ph - 0.006, ph + 0.006, 0.0005):
            g = np.arange(ph2 % P2, t1, P2)
            s = media_na_grade(env, g[g >= t0], fr)
            if s > melhor[0]:
                melhor = (s, P2, ph2 % P2)
    s, P, ph = melhor
    aleatorio = np.mean([media_na_grade(env, (lambda g: g[g >= t0])(np.arange(np.random.uniform(0, P), t1, P)), fr)
                         for _ in range(40)])
    g = np.arange(ph, dur, P)
    e = env[np.minimum(np.round(g / fr).astype(int), len(env) - 1)]
    par = 0 if e[0::2].mean() >= e[1::2].mean() else 1
    fase_sem = ph + par * P
    # desvio local a cada ~12 s (a grade é fixa; se algum trecho passar de ~30 ms, a faixa tem variação de tempo)
    locais = []
    for a in np.arange(t0, t1 - 6, 12.0):
        gg = g[(g >= a) & (g < a + 12)]
        res = [(media_na_grade(env, gg + off, fr), off) for off in np.arange(-0.04, 0.0401, 0.005)]
        locais.append({'ini': round(float(a), 1), 'desvio_ms': round(max(res)[1] * 1000)})
    out = {
        'arquivo': Path(musica).name,
        'colcheia_s': round(float(P), 5),
        'bpm_colcheia': round(60 / float(P), 2),
        'seminima_s': round(2 * float(P), 5),
        'bpm_sentido': round(30 / float(P), 2),
        'fase_colcheia_s': round(float(ph), 4),
        'fase_seminima_s': round(float(fase_sem), 4),
        'confianca': round(float(s / max(aleatorio, 1e-6)), 2),
        'desvio_local': locais,
        'seminimas_s': [round(float(x), 3) for x in np.arange(fase_sem, dur, 2 * P)],
        'nota': 'semínima k = fase_seminima_s + k*seminima_s; tempo 1 do compasso: confirmar pela letra',
    }
    saida.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"colcheia {out['colcheia_s']} s ({out['bpm_colcheia']} BPM), pulso sentido {out['bpm_sentido']} BPM, "
          f"semínima a partir de {out['fase_seminima_s']} s, confiança {out['confianca']}x o acaso")
    print('desvio local (ms):', ' '.join(f"{d['ini']:.0f}s:{d['desvio_ms']:+d}" for d in locais))


if __name__ == '__main__':
    main()
