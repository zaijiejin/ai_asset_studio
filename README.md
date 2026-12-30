# AI Asset Studio

AI Asset Studio 是一款面向 AI 素材创作者、设计师及独立开发者的轻量级 AI 视觉素材创作工具，旨在提供一个灵活、可控、高效的自主素材创作平台。

用户可以根据自身创作需求，自定义 Prompt、配置 AI 生图 API、组合视觉特征及调整生成参数，快速构建角色形象、外貌特征、服装穿搭、场景背景及其他个性化视觉素材，降低素材创作门槛，提高 AI 素材生产效率。

项目支持本地化部署，采用 Python 3.11+、Streamlit、httpx、Pillow、SQLite 与 python-dotenv 构建，为创作者提供自主、灵活、可扩展的 AI 素材创作体验。

### 1.角色生成功能预览

![工作台首页](assets/workbench.png)

### 2.外貌特征功能预览
![工作台首页](assets/appearance.png)

### 3.穿搭素材功能预览
![工作台首页](assets/style.png)

### 4.背景图片功能预览
![工作台首页](assets/background.png)

### 5.自定义素材功能预览
![工作台首页](assets/custom.png)

### 6.素材库功能预览
![工作台首页](assets/material.png)


## 启动

只需申请一个 Seedream 生图 API 即可使用！！！！！

- macOS 双击 [启动工作台.command](启动工作台.command)。
- Windows 双击 [启动工作台.bat](启动工作台.bat)。
- 首次启动会在项目内创建 `.venv` 并安装依赖。若电脑没有可用的 Python，请先安装 Python 3.11 或更新版本。从其他设备复制项目时，请在新设备上重新创建虚拟环境。
- 启动后使用终端显示的本地网址，通常为 [http://127.0.0.1:8501](http://127.0.0.1:8501)。在启动它的终端按 Ctrl+C 停止服务。

也可以在项目目录中手动运行。macOS 示例使用 Python 3.12。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Windows 在 PowerShell 中运行以下命令。

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 生成第一张图片

### 豆包 Seedream 5.5

在项目的 `.env` 中设置 `ARK_API_KEY` 后启动，或在左栏选择「豆包 Seedream 5.5」输入会话密钥。若同时配置了两家密钥，优先选择豆包。模型为 `doubao-seedream-5-5-261028`。使用「自定义素材」可直接在 Prompt 框替换完整提示词。透明贴纸请选择「透明背景」和「2K · 自动比例」。使用 PNG，保留水印，按张计费。支持参考图。详见[火山方舟图片生成文档](https://console.volcengine.com/ark/region%3Acn-beijing/docs/image-generation-api)。

### 本地演示与 OpenAI

1. 没有密钥时默认使用「本地演示」。演示会离线生成明确标注的占位图，适合试用预览、批量导出、历史记录和 Seed。首页的[林夏示例图](assets/linxia.png)由 Codex 内置 image_gen 制作，[原始提示词](assets/linxia-prompt.txt)随项目提供。
2. 要生成 AI 图片，在侧栏把「生成设置」切到 OpenAI Images，输入本次会话使用的 API Key。也可以复制 [.env.example](.env.example) 为 `.env`，填写 `OPENAI_API_KEY` 后刷新页面。环境变量优先于文件。默认模型为 `gpt-image-2.6-flare`，可在 `OPENAI_IMAGE_MODEL` 中换为 `gpt-image-2.6-sunburst`。已配置有效模型和密钥时，打开新会话默认选中 OpenAI。
3. 在中栏配置参数。英文 Prompt 会自动更新，中文补充描述原样保留。可以直接编辑，点击「恢复自动」重建。修改影响 Prompt 的字段后，可用「找回上次编辑」恢复之前的手写内容。
4. 点击生成。OpenAI 模式会把实际 Prompt 和可选参考图发给模型，按 [Images API](https://developers.openai.com/api/docs/guides/image-generation) 请求计费。右栏可下载 PNG、查看实际 Prompt 与文件位置，或按原参数单独重做一张。原图会保留。

## 素材和复用

| 模块 | 操作 |
| --- | --- |
| 角色生成 | 设置 18～80 岁的成年角色、外貌、性格、风格、服装、构图和背景。选「透明背景」时同时设置 API 透明输出。 |
| 外貌特征 | 支持发型、发色、眼睛、脸型、体型。每个选项生成一张，整组共用视角、构图、光影、风格和背景色。多选时保留 `{feature_value}`，它将按顺序替换成每个选项的英文描述。 |
| 穿搭素材 | 选择休闲、运动、商务、校园、街头、复古等风格，支持真人全身、半身、服装平铺和人台展示。 |
| 背景图片 | 可直接输入场景、氛围、配色和光线，画面方向跟随图片尺寸。 |
| 自定义素材 | 填写主题和补充描述，可自定风格，适合图标、道具、吉祥物等。 |
| 素材库 | 按类别筛选和翻页。选择图片后点「载入参数」回到编辑器，可切换当前模型再次生成。 |

- 在「高级设置」上传 PNG、JPG 或 WebP 参考图后，同一批次共用此图。上传限制为 12 MB、2000 万像素，编码过大时也需缩小。参考图不写入图库，重新载入历史时需要再次上传。各图的一致性取决于模型。
- 参考图和 Seed 按模型能力提供。OpenAI Images 当前支持参考图，不开放 Seed。本地演示中相同的 Prompt、尺寸、背景与 Seed 可复现相同占位图。
- 批量任务会逐张请求。若中途出错，之前成功的图片已保存。可在当前页面下载最近一组的 ZIP，也可从素材库逐张下载。
- `data/images/` 保存 PNG，`data/assets.sqlite3` 保存实际使用的 Prompt、参数、模型和文件位置。可以在首次生成前用 `AI_ASSET_STUDIO_DATA_DIR` 设置存储目录。备份时请保留两者，数据库记录使用绝对路径。

## 测试与扩展

在项目目录执行 `.venv/bin/python -m unittest discover -s tests -v`。Windows 使用 `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`。测试在临时目录中运行，不会调用付费接口。具体检查见[测试记录](TESTING.md)。

- 新模型实现 `studio/providers.py` 中的 `ImageProvider`，在 `StudioService` 中注册，声明支持的尺寸、参考图、透明背景和 Seed。
- 新素材类型在 `studio/prompts.py` 增加模板，在 `studio/editor.py` 添加表单和导航项，在 `studio/workflow.py` 设置素材名称。预览和导出逻辑位于 `studio/gallery.py`，图片和数据库写入由 `studio/repository.py` 负责。
