# Temu 美国站 AI 运营助手 | Temu US AI Seller Assistant

![Temu 美国站运营助手「一键全流程」界面 · Temu US AI Seller Assistant — product details and workflow steps](./temu-workflow.webp)

[下载发布版 · Download release](https://github.com/zhw832019-afk/Temu-Assistant/releases/latest) · [English guide](#english-guide) · [问题反馈 · Issues](https://github.com/zhw832019-afk/Temu-Assistant/issues)

**中文界面，双语教程。** 这是独立开发的本地工具，非 Temu 官方产品。每个人在自己的电脑上运行。可以分享下载链接，不能把自己浏览器里的 127.0.0.1 当作公共网址。

**Chinese interface with a bilingual guide.** This independent desktop-hosted tool is not affiliated with Temu. Share the download link. Each user runs a separate copy on their computer.

## 中文使用教程

### 1. 下载和安装

1. 打开上方下载链接，在 Assets 下点击 **Source code (zip)**，将压缩包全部解压到可写文件夹。打开含 app.py、requirements.txt 和 start.bat 的那一层。
2. Windows 10/11 用户从 [Python 官网](https://www.python.org/downloads/) 安装 64 位 Python，建议使用已测试的 3.14，勾选添加到 PATH，保留 pip 和 venv。安装后重新打开终端。
3. 双击 **start.bat**。首次运行会建立 .venv 并联网安装依赖。保持终端窗口打开，看到本机地址后在浏览器打开，通常为 http://127.0.0.1:8501 。按 Ctrl+C 停止，日后双击同一脚本重新启动。
4. macOS 和 Linux 请在项目目录使用下方命令。Windows 如需手动安装，在该目录打开 PowerShell 并使用 Windows 命令。

**Windows · PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
```

**macOS / Linux · Terminal**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address=127.0.0.1
```

### 2. 不用密钥先试一次

打开「自动计算利润及保本价」，输入真实采购价、物流费用、售价和汇率。汇率按 1 美元兑换多少人民币填写，注意每个输入框的币种。也可在「产品图片预览」上传一张本地 JPG，查看像素和比例。设置中的演示模式只用于试界面，占位文字不能用于选品或上架。

### 3. 接入 AI 和搜索

在「⚙ 设置」选择服务商，输入自己的 API Key 和账号有权使用的模型名。核对 Base URL 属于可信服务商，点击「测试连接」，成功后「保存设置」。需要真实输出时关闭演示模式。联网搜索单独配置，可先关闭，或选择搜索引擎并点击「测试搜索」。Tavily 和 Serper 需要各自的密钥。调用可能计费。

### 4. 从单个商品开始

在「一键全流程」填写「商品名称 / 核心关键词」。例如输入 Bamboo Storage Box，规格填 30 × 20 × 10 cm、2 件装，使用场景填桌面收纳，补充说明填“美区英文文案，尺寸用英寸，不虚构承重”。这是示例，请换成实物数据。选择所需步骤，点击「开始全自动生成」，核对尺寸、件数、成本和卖点后下载完整 .md 方案。程序不会自动提交商品到店铺。

### 5. 分模块操作 / Module reference

| 中文菜单 | 操作与结果 | English instructions |
|---|---|---|
| 一键全流程 | 填商品资料并运行，下载完整方案 | Enter a product and download the resulting Markdown plan. |
| 市场分析 | 输入英文搜索词，勾选联网搜索后开始分析，核实来源 | Use English search terms and verify the sources before relying on results. |
| 产品策略 | 引用同名商品最近的市场分析，生成定位与组合建议 | Reuse the latest matching market report to plan positioning and bundles. |
| 商品标题及文案指令 | 生成英文标题和卖点，复核限制词与长度 | Draft English titles and selling points. Check length and restricted terms. |
| 产品图片预览 | 上传 JPG、PNG 或 WebP，检查比例、像素、文件大小和白底 | Check image dimensions, ratio, size and background. AI critique requires a vision model. |
| AI 作图指令 | 生成提示词，再交给绘图工具并附实拍图 | Send the prompts and a reference photo to an image tool. |
| 视频脚本指令 | 生成分镜和脚本，另用视频工具制作 | Generate a storyboard and script for a separate video tool. |
| 广告优化 | 导入 CSV 或 XLSX，核对报表字段后分析 | Upload a CSV or XLSX ad report and verify the columns. |
| 评论分析 | 每行粘贴一条评论，或上传 CSV、XLSX、TXT | Paste one review per line or upload CSV, XLSX or TXT. |
| 自动计算利润及保本价 | 输入实际费用和汇率，检查保本价 | Enter actual costs and exchange rate to estimate break-even price. |
| 批量商品指令 | 下载模板，每行一个商品，保留 name 列 | Keep the required name column and use one product per row. |
| 历史草稿保存 | 按功能或关键词查找，删除前先备份 | Filter local drafts by feature or keyword. Back up before deleting. |
| ⚙ 设置 | 测试模型及搜索服务后保存 | Test and save provider and search settings. |

### 6. 批量处理和故障排查

先下载模板，用两行商品试跑。上传 XLSX 或 CSV，检查预览，选步骤再开始批量生成。完成后下载汇总 Excel 和分商品 ZIP。批量调用前确认额度。

- 找不到 Python 或 pip 时，检查安装路径。若 py 不可用但 python 可用，把第一行的 py -3 换为 python。
- 安装超时请检查 PyPI 访问和网络代理。缺少模块时重新执行对应系统的 pip 安装命令。
- 网页打不开时检查终端是否仍在运行。端口被占用时在启动命令末尾加 `--server.port=8502`，访问 http://127.0.0.1:8502 。旧隧道地址、他人的 localhost 和关闭后的服务均不可用。
- AI 报错先检查密钥、模型权限、余额和服务可用地区。搜索失败可先关闭联网搜索。不要在反馈截图中暴露密钥。

### 7. 隐私与测试范围

配置和密钥可能以明文写入 config.json，草稿存于 data/。不要分享这些文件，不要将单用户服务直接暴露到公网。start_public.bat 也只会启动本机模式。请求会把相应输入发往所选外部服务，先去除客户和订单隐私信息。升级时解压到新目录，先备份旧配置和草稿。

已在 Windows、Python 3.14、已有依赖环境下验证启动和 13 个页面加载。尚未覆盖全新环境安装、所有网络、macOS、Linux 或付费服务实测。

## English guide

### 1. Install and launch

Open **Download release → Assets → Source code (zip)**. Extract everything to a writable folder. Find the directory containing app.py and requirements.txt. Install 64-bit [Python](https://www.python.org/downloads/) with pip and venv. Python 3.14 was used for the Windows test.

On Windows 10/11, enable PATH during installation and double-click **start.bat**. The first launch creates a virtual environment and needs internet access to install dependencies. For manual setup, run the **Windows · PowerShell** or **macOS / Linux · Terminal** commands above from the extracted project folder. Keep the terminal open. Visit the address it prints, usually http://127.0.0.1:8501 . Press Ctrl+C to stop.

### 2. Test without a key and configure AI

Use the module table above to identify the Chinese menu labels. Try the profit calculator with actual costs and CNY per USD, or upload a local JPG for basic image checks. Demo mode returns placeholders. Do not use them for business decisions.

Open ⚙ 设置, select a provider, enter your own API key and an authorized model name, and verify the provider URL. Click 测试连接 (test connection), then 保存设置 (save). Disable demo mode for real output. Search is optional. Test it separately with 测试搜索. Tavily and Serper require separate keys. Provider charges may apply.

### 3. Create your first listing

Choose 一键全流程. In the required product name field, try “Bamboo Storage Box”. Add dimensions, quantity, audience and factual constraints, for example “30 × 20 × 10 cm, 2-pack, desk organization, US English, inches, no unsupported load claims.” Replace sample details with real specifications. Select steps, click 开始全自动生成 and download the Markdown plan. Review claims and prices manually. This workflow does not publish listings to Temu.

### 4. Batch processing

Open 批量商品指令 and download the XLSX template. Start with two rows. Keep the required `name` column. Upload XLSX or CSV, preview it, select steps and click 开始批量生成. Download the summary workbook and ZIP of individual plans. Check usage limits before processing larger batches.

### 5. Troubleshooting and privacy

- If Windows cannot find py, use python instead of py -3 when available. For missing packages, rerun the pip command above and confirm access to PyPI.
- If the browser cannot connect, keep the server running. For a busy port append `--server.port=8502` to the launch command and open http://127.0.0.1:8502 . Another person's localhost or an expired tunnel will not work.
- For API errors, check model access, balance, regional availability and credentials. Disable web search to isolate search failures.
- Keep config.json and data/ private. API keys may be stored in plain text. Back up local files before upgrading. Each user needs a separate copy. Both launchers are local-only. Never expose this single-user app as a shared public server. Remove personal information before sending inputs to external providers.
- Startup and all 13 pages were checked on Windows with existing dependencies. Clean installs, other operating systems, paid APIs and all network conditions were not verified.

