"""CPU Qwen3-ASR with an on-demand shared library."""
import array
import ctypes as c
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import weakref

from .types import AudioChunk, TranscriptSegment

LIBRARY = Path(__file__).resolve().parents[1] / 'artifacts/native/libqwen_asr.so'
REVISION = '924694251d9e0f18e5d86bbd06aa3ab5f870002d'


def prepare(model):
    if not (Path(model).expanduser() / 'model.safetensors').is_file():
        raise FileNotFoundError(f'请将 model 指向本地 Qwen3-ASR 模型目录，当前为 {model}')
    os.environ['OPENBLAS_NUM_THREADS'] = '2'
    if LIBRARY.is_file() and LIBRARY.stat().st_size:
        return
    LIBRARY.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LIBRARY.parent) as tmp:
        src = Path(tmp)
        try:
            subprocess.run(['git', 'init', '-q'], cwd=src, check=True)
            subprocess.run(['git', 'fetch', '--depth=1', 'https://github.com/antirez/qwen-asr.git',
                            REVISION], cwd=src, check=True)
            subprocess.run(['git', 'checkout', '-q', '--detach', REVISION], cwd=src, check=True)
            subprocess.run(['cc', '-O3', '-march=native', '-ffast-math', '-fPIC', '-shared',
                            '-DUSE_BLAS', '-DUSE_OPENBLAS', *sorted(src.glob('qwen_asr*.c')),
                            '-lopenblas', '-lm', '-pthread', '-o', src / LIBRARY.name], check=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise RuntimeError(f'原生转写构建失败，请检查 Git、网络、编译器和 OpenBLAS：{exc}') from exc
        (src / LIBRARY.name).replace(LIBRARY)


def _library():
    lib = c.CDLL(str(LIBRARY))
    lib.qwen_set_threads.argtypes = [c.c_int]
    lib.qwen_set_threads.restype = None
    lib.qwen_load.argtypes = [c.c_char_p]
    lib.qwen_load.restype = c.c_void_p
    lib.qwen_free.argtypes = [c.c_void_p]
    lib.qwen_free.restype = None
    lib.qwen_transcribe_audio.argtypes = [c.c_void_p, c.POINTER(c.c_float), c.c_int]
    # Keep the original pointer so we can release the allocated UTF-8 string.
    lib.qwen_transcribe_audio.restype = c.c_void_p
    lib.free.argtypes = [c.c_void_p]
    lib.free.restype = None
    return lib


class Recognizer:
    def __init__(self, model, device='cpu', dtype='auto'):
        if device != 'cpu' or dtype != 'auto':
            raise ValueError('Native Qwen requires device=cpu and dtype=auto')
        self.model = Path(model).expanduser()
        self._ctx = None

    def transcribe(self, chunk: AudioChunk):
        if chunk.sample_rate != 16000:
            raise ValueError('Native Qwen requires 16 kHz PCM')
        pcm = array.array('h', chunk.pcm)
        if sys.byteorder != 'little':
            pcm.byteswap()
        end = chunk.start + chunk.duration
        if not pcm:
            return TranscriptSegment(chunk.start, end, '')
        if not self._ctx:
            prepare(self.model)
            self._lib = _library()
            self._lib.qwen_set_threads(2)
            self._ctx = self._lib.qwen_load(os.fsencode(self.model))
            if not self._ctx:
                raise RuntimeError('Cannot load native Qwen model')
            weakref.finalize(self, self._lib.qwen_free, self._ctx)

        audio = array.array('f', (x / 32768 for x in pcm))
        samples = (c.c_float * len(audio)).from_buffer(audio)
        result = self._lib.qwen_transcribe_audio(self._ctx, samples, len(audio))
        if not result:
            raise RuntimeError('Native Qwen transcription failed')
        try:
            text = c.string_at(result).decode('utf-8').strip()
        finally:
            self._lib.free(result)
        return TranscriptSegment(chunk.start, end, text)

    def metrics(self):
        return {'backend': 'native', 'device': 'cpu'} if self._ctx else {}
