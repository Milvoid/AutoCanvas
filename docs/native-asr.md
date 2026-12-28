# 原生 Qwen3-ASR（Linux CPU）

按 [README](../README.md) 完成基础安装和登录，保持虚拟环境激活。不需要 `.[asr]`、PyTorch 或 CUDA。

首次准备（Debian/Ubuntu，已有本地模型可跳过下载）：

```sh
sudo apt install build-essential git libopenblas-dev
hf download Qwen/Qwen3-ASR-0.6B --local-dir runtime/models/Qwen3-ASR-0.6B
```

修改 `config.toml` 中的对应项。设置页保存的配置优先于 `config.toml`，如有冲突请同步修改。

```toml
asr_backend = "native"
device = "cpu"
asr_dtype = "auto"
model = "runtime/models/Qwen3-ASR-0.6B"
```

在项目根目录启动：

```sh
python -m autocanvas --config config.toml serve
```

使用 `native` 时，`serve` 启动或首次转写会检查 `artifacts/native/libqwen_asr.so`。文件缺失时从 GitHub 获取固定版本的 [qwen-asr](https://github.com/antirez/qwen-asr) 并在本机编译，后续直接复用。`transcribe` 和 `process` 可独立运行，无需先启动 `serve`。
