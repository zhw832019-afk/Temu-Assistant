# Temu Assistant · Temu 美国站运营助手

市场分析、选品策略、英文商品文案、图片和视频提示词、广告与评论分析、利润试算和草稿管理。非 Temu 官方产品。

**[下载发布版](https://github.com/zhw832019-afk/Temu-Assistant/releases/latest)** · 本项目在自己的电脑上运行。请分享下载链接，不要分享浏览器中的本机地址。

## Windows 10 / 11

1. 从 [Python 官网](https://www.python.org/downloads/windows/) 安装 64 位 Python 3.12 或 3.14，启用 PATH 和 pip。
2. 下载 Source code (zip)，右键全部解压到可写目录。不要在压缩包内直接运行。
3. 双击 start.bat。首次启动需要联网安装依赖，请保持窗口打开。如浏览器未弹出，打开终端显示的地址，通常是 http://127.0.0.1:8501 。
4. 在设置中选择模型服务，填写自己的密钥。可先用模拟模式熟悉流程，模拟结果不是真实市场数据。利润试算无需密钥。

## macOS / Linux

安装含 venv 的 Python 3.12 或 3.14，在解压目录执行以下命令。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address=127.0.0.1
```

## 无法打开时

- 没有 Python 或找不到 py 命令，请安装 Python 后重新打开终端。在 Windows 可用 python 替代 python3，虚拟环境解释器为 .venv\Scripts\python.exe。
- 安装超时请检查网络及能否访问 PyPI。端口冲突可在启动命令末尾加 --server.port=8502。
- 搜索和 AI 功能取决于当地网络、服务商、模型权限及额度，第三方服务可能收费。只有提示词的模块不直接生成图片或视频。
- 本版本没有托管在线服务。手机或另一台电脑无法通过你的 localhost 使用。原 start_public.bat 已改为本机启动，旧临时隧道不再使用。

## 数据与隐私

单人本地使用。配置和密钥可能以明文保存在 config.json，历史草稿保存在 data/。请勿上传或转发这两项。不同使用者应各自解压独立副本。不要把本程序直接部署到公开服务器。使用 AI 或搜索时，相应内容会发送至所选服务，请先移除敏感信息。

已在 Windows Python 3.14 环境通过 13 个页面的加载测试。未覆盖所有操作系统、网络和第三方模型。
