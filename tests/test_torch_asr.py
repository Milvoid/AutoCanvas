from contextlib import nullcontext
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from autocanvas.asr import Recognizer
from autocanvas.types import AudioChunk


class TorchASRTests(unittest.TestCase):
    def test_cuda_inference_uses_configured_gpu_and_reports_allocator_metrics(self):
        cuda = SimpleNamespace(memory_allocated=Mock(return_value=100),
                               memory_reserved=Mock(return_value=200),
                               max_memory_allocated=Mock(return_value=150))
        torch = SimpleNamespace(cuda=cuda, bfloat16=object(), inference_mode=nullcontext)
        model = SimpleNamespace(device='cuda:1', dtype='torch.bfloat16')
        engine = Mock(model=model)
        engine.transcribe.return_value = [SimpleNamespace(text=' 结果 ')]
        factory = Mock(return_value=engine)
        qwen = SimpleNamespace(Qwen3ASRModel=SimpleNamespace(from_pretrained=factory))
        chunk = AudioChunk(b'\x00\x10'*160, 16000, 7)

        with patch.dict('sys.modules', {'torch': torch, 'qwen_asr': qwen}):
            recognizer = Recognizer('local-model', device='cuda:1', dtype='bfloat16')
            self.assertEqual(recognizer.metrics(), {})
            self.assertEqual(recognizer.transcribe(chunk).text, '结果')
            recognizer.transcribe(chunk)
            self.assertEqual(recognizer.metrics(), {
                'backend': 'torch', 'dtype': 'torch.bfloat16', 'device': 'cuda:1',
                'tensor_bytes': 100, 'reserved_bytes': 200, 'peak_tensor_bytes': 150,
            })

        factory.assert_called_once_with('local-model', device_map='cuda:1',
                                        dtype=torch.bfloat16, local_files_only=True)
        cuda.memory_allocated.assert_called_once_with('cuda:1')
        cuda.memory_reserved.assert_called_once_with('cuda:1')
        cuda.max_memory_allocated.assert_called_once_with('cuda:1')

    def test_cpu_metrics_do_not_touch_cuda(self):
        recognizer = Recognizer(device='cpu')
        recognizer._model = SimpleNamespace(model=SimpleNamespace(dtype='torch.float32'))
        with patch.dict('sys.modules', {'torch': SimpleNamespace()}):
            self.assertEqual(recognizer.metrics(), {'backend': 'torch', 'dtype': 'torch.float32'})
