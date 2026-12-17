# NVIDIA CUDA 转写配置

在项目虚拟环境中按 [PyTorch 官方说明](https://pytorch.org/get-started/locally/) 安装与 NVIDIA 驱动兼容的 CUDA 版 PyTorch，然后安装转写依赖并预下载模型：

```sh
python -m pip install -e '.[asr]'
hf download Qwen/Qwen3-ASR-0.6B
```

在 `config.toml` 或 WebUI「全部设置」中配置：

```toml
asr_backend = "torch"
device = "cuda:0"
model = "Qwen/Qwen3-ASR-0.6B"
asr_dtype = "auto"
```

`hf` 来自 [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/guides/cli)。如果权重已下载到独立目录，直接将 `model` 设为该目录的绝对路径。`auto` 保留模型原始精度；显卡不支持 BF16 时可改为 `float16`。WebUI 保存的设置优先于 TOML。
