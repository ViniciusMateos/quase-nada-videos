"""Acha em que ponto da música cada clipe ao vivo está (modo show).

Uso:
    python alinhar_ao_vivo.py <musica> <pasta-dos-brutos> <saida.json>

Compara o cromagrama (harmonia) do áudio de cada clipe com a faixa de estúdio,
deslizando o clipe pela música. Se o show usa o playback ou a banda segue o
tempo do disco, o pico é nítido e dá o ponto exato: com isso dá pra sincronizar
o vídeo com a música (boca batendo com a letra) e emendar música e público
cantando sem sair do tempo nem do tom.

Saída por clipe: posição na música (`musica_s` = onde o segundo 0 do clipe
cai na faixa), a nota do encaixe (`z`, quantos desvios acima do acaso; >= 6 é
encaixe certo) e o tom (0 = mesmo tom do disco).
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np

SR = 22050
HOP = 512
VIDEO_EXT = {'.mp4', '.mov', '.m4v', '.mkv', '.webm'}


def carregar(path):
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / 'a.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-vn', '-ac', '1', '-ar', str(SR), str(wav)],
                       check=True)
        y, _ = librosa.load(wav, sr=SR, mono=True)
    return y


def croma(y):
    c = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=HOP)
    c = c / (np.linalg.norm(c, axis=0, keepdims=True) + 1e-9)
    return c


def deslizar(clipe, musica):
    """Similaridade média (cosseno) do clipe em cada deslocamento dentro da música."""
    n, m = clipe.shape[1], musica.shape[1]
    if n >= m:
        return np.array([])
    tam = 1 << int(np.ceil(np.log2(n + m)))
    acc = np.zeros(m - n + 1)
    for k in range(12):
        a = np.fft.rfft(musica[k], tam)
        b = np.fft.rfft(clipe[k][::-1], tam)
        acc += np.fft.irfft(a * b, tam)[n - 1:m]
    return acc / n


def alinhar(y_clipe, c_musica):
    c = croma(y_clipe)
    melhor = None
    for tom in range(12):
        sim = deslizar(np.roll(c, tom, axis=0), c_musica)
        if not len(sim):
            return None
        i = int(np.argmax(sim))
        # acaso = distribuição da similaridade longe do pico
        longe = np.concatenate([sim[:max(0, i - 40)], sim[i + 40:]])
        z = (sim[i] - longe.mean()) / (longe.std() + 1e-9) if len(longe) > 20 else 0
        if melhor is None or z > melhor['z']:
            melhor = {'musica_s': round(i * HOP / SR, 3), 'sim': round(float(sim[i]), 3), 'z': round(float(z), 1),
                      'tom': tom if tom <= 6 else tom - 12}
    return melhor


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('musica')
    ap.add_argument('brutos')
    ap.add_argument('saida')
    a = ap.parse_args()
    c_musica = croma(carregar(a.musica))
    res = []
    for v in sorted(p for p in Path(a.brutos).iterdir() if p.suffix.lower() in VIDEO_EXT):
        y = carregar(v)
        dur = len(y) / SR
        r = alinhar(y, c_musica) or {}
        # pedaços de 6 s mostram se o clipe pula de lugar (corte de música, troca de faixa)
        pedacos = []
        for ini in np.arange(0, max(0.0, dur - 6) + 0.01, 3):
            p = alinhar(y[int(ini * SR):int((ini + 6) * SR)], c_musica)
            if p:
                pedacos.append({'clipe_s': round(float(ini), 1), **p})
        r.update({'clipe': v.name, 'dur_s': round(dur, 2), 'pedacos': pedacos})
        res.append(r)
        bons = sum(1 for p in pedacos if p['z'] >= 6)
        print(f"{v.name}: {dur:5.1f}s  musica_s={r.get('musica_s')}  z={r.get('z')}  tom={r.get('tom')}  "
              f"pedacos_encaixados={bons}/{len(pedacos)}", flush=True)
    Path(a.saida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
