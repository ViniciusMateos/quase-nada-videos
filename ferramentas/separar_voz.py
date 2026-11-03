"""Separa a voz da música (acapella + instrumental) com MDX-Net em ONNX, no CPU.

Uso:
    python separar_voz.py <musica> <pasta_saida>

Grava `voz.wav` e `instrumental.wav` (44,1 kHz estéreo). Pra que serve:
- transcrever a VOZ isolada: o whisper em cima da música erra o tempo das
  palavras em até 0,5 s (e às vezes a palavra); na voz isolada fica no lugar;
- achar o ataque exato de cada sílaba (legenda que entra junto com o canto);
- mixagens (tirar/abaixar a voz num trecho).

Modelo: UVR-MDX-NET-Voc_FT (~64 MB) em ferramentas/modelos/; baixa sozinho
no 1º uso do repositório público de modelos do Ultimate Vocal Remover.
"""
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import librosa
import numpy as np
import onnxruntime as ort
import soundfile as sf

MODELO = Path(__file__).parent / 'modelos' / 'UVR-MDX-NET-Voc_FT.onnx'
URL = 'https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR-MDX-NET-Voc_FT.onnx'
# parâmetros desse modelo (model_data do UVR): n_fft 7680, dim_f 3072, dim_t 2^8, compensação 1,021
N_FFT, HOP, DIM_F, DIM_T, COMPENSA = 7680, 1024, 3072, 256, 1.021
SR = 44100
CHUNK = HOP * (DIM_T - 1)
TRIM = N_FFT // 2
GEN = CHUNK - 2 * TRIM


def espectro(x):
    """[2, CHUNK] -> [1, 4, DIM_F, DIM_T] (L real, L imag, R real, R imag)."""
    X = librosa.stft(x, n_fft=N_FFT, hop_length=HOP, window='hann', center=True, pad_mode='reflect')
    X = X[:, :DIM_F]
    return np.stack([X[0].real, X[0].imag, X[1].real, X[1].imag])[None].astype(np.float32)


def onda(S):
    """[1, 4, DIM_F, DIM_T] -> [2, CHUNK]."""
    S = np.pad(S[0], ((0, 0), (0, N_FFT // 2 + 1 - DIM_F), (0, 0)))
    X = np.stack([S[0] + 1j * S[1], S[2] + 1j * S[3]])
    return librosa.istft(X, hop_length=HOP, window='hann', center=True, length=CHUNK)


def separar(mix, sessao):
    """mix [2, n] -> voz [2, n]. Janelas de CHUNK com margem TRIM dos dois lados."""
    n = mix.shape[1]
    pad = GEN - n % GEN
    x = np.concatenate([np.zeros((2, TRIM)), mix, np.zeros((2, pad + TRIM))], axis=1)
    entrada = sessao.get_inputs()[0].name
    voz = []
    for i in range(0, n + pad, GEN):
        S = espectro(x[:, i:i + CHUNK])
        # média com a inversão de fase tira ruído do modelo (o "denoise" do UVR)
        est = 0.5 * (sessao.run(None, {entrada: S})[0] - sessao.run(None, {entrada: -S})[0])
        voz.append(onda(est)[:, TRIM:-TRIM])
        print(f'\r  {min(100, round(100 * (i + GEN) / (n + pad)))}%', end='', flush=True)
    print()
    return np.concatenate(voz, axis=1)[:, :n] * COMPENSA


def main():
    musica, pasta = sys.argv[1], Path(sys.argv[2])
    pasta.mkdir(parents=True, exist_ok=True)
    if not MODELO.exists():
        MODELO.parent.mkdir(exist_ok=True)
        print('baixando modelo de voz (~64 MB)...')
        urllib.request.urlretrieve(URL, MODELO)
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / 'm.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', musica, '-vn', '-ac', '2', '-ar', str(SR), str(wav)], check=True)
        mix, _ = sf.read(str(wav), dtype='float32', always_2d=True)
    mix = mix.T
    sessao = ort.InferenceSession(str(MODELO), providers=['CPUExecutionProvider'])
    voz = separar(mix, sessao)
    sf.write(pasta / 'voz.wav', voz.T, SR, subtype='PCM_16')
    sf.write(pasta / 'instrumental.wav', (mix - voz).T, SR, subtype='PCM_16')
    print(f'voz.wav e instrumental.wav em {pasta}')


if __name__ == '__main__':
    main()
