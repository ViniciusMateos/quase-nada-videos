"""Transcreve áudio (música ou clipe) com o tempo de cada palavra.

Uso:
    python transcrever.py <arquivo> <saida.json> [--ini S] [--fim S] [--modelo turbo]

Serve pra letra da música (trechos de letra na tela, achar refrão) e pra saber
o que se ouve num clipe ao vivo (público cantando, artista falando). Roda local
no CPU com faster-whisper (modelo turbo, int8). Tempos na saída já somam o
--ini, ou seja, são tempos do arquivo original.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import soundfile as sf
from faster_whisper import WhisperModel

MODELOS = {'turbo': 'large-v3-turbo', 'small': 'small', 'medium': 'medium'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('arquivo')
    ap.add_argument('saida')
    ap.add_argument('--ini', type=float, default=0.0)
    ap.add_argument('--fim', type=float)
    ap.add_argument('--modelo', default='turbo')
    ap.add_argument('--musica', action='store_true', help='letra cantada: sem filtro de voz, contexto da letra')
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / 'a.wav'
        cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', str(a.ini), '-i', a.arquivo]
        if a.fim:
            cmd += ['-t', str(a.fim - a.ini)]
        subprocess.run(cmd + ['-vn', '-ac', '1', '-ar', '16000', str(wav)], check=True)
        modelo = WhisperModel(MODELOS.get(a.modelo, a.modelo), device='cpu', compute_type='int8')
        # passa o áudio já carregado: o decode_audio do faster-whisper quebra com PyAV novo
        audio, _ = sf.read(str(wav), dtype='float32')
        # sem contexto da frase anterior: com contexto, em música ele "continua" a letra e inventa
        # verso (o "nada, nada, mais nada" no lugar do refrão 3 de Tons de Marrom)
        segs, info = modelo.transcribe(audio, language='pt', word_timestamps=True, beam_size=5,
                                       vad_filter=not a.musica, condition_on_previous_text=False)
        res = []
        for s in segs:
            res.append({'ini': round(s.start + a.ini, 2), 'fim': round(s.end + a.ini, 2), 'texto': s.text.strip(),
                        'palavras': [{'p': w.word.strip(), 'ini': round(w.start + a.ini, 2), 'fim': round(w.end + a.ini, 2),
                                      'conf': round(w.probability, 2)} for w in (s.words or [])]})
            print(f"{s.start + a.ini:7.2f}-{s.end + a.ini:7.2f}  {s.text.strip()}", flush=True)
    Path(a.saida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
