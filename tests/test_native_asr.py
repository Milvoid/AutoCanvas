import ctypes
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from autocanvas import native_asr
from autocanvas.asr_worker import ProcessRecognizer, _serve
from autocanvas.types import AudioChunk


def native_worker(connection, options):
    # Patch inside the spawned worker, leaving the real checkout and cache untouched.
    library = Path(options['model']) / 'libqwen_asr.so'

    def build(command, **kwargs):
        if command[0] == 'cc':
            Path(command[-1]).write_bytes(b'compiled')

    def load(path):
        if Path(path).read_bytes() != b'compiled':
            raise OSError('library not built')
        lib = Mock()
        lib.qwen_load.return_value = 1
        lib.qwen_transcribe_audio.return_value = b'hello'
        return lib

    with patch.object(native_asr, 'LIBRARY', library), \
            patch.object(native_asr.subprocess, 'run', side_effect=build), \
            patch.object(ctypes, 'CDLL', side_effect=load):
        _serve(connection, options)


class NativeTests(unittest.TestCase):
    def test_standalone_transcription_builds_missing_library_without_serve(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'model.safetensors').touch()
            worker = ProcessRecognizer(tmp, 'cpu', backend='native', worker_target=native_worker)
            try:
                result = worker.transcribe(AudioChunk(b'\x00\x40' * 160, 16000, 0))
                self.assertEqual(result.text, 'hello')
                self.assertTrue(Path(tmp, 'libqwen_asr.so').is_file())
            finally:
                worker.close()
