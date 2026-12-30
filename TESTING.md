# AI Asset Studio 测试记录

实际测试环境为 macOS Apple Silicon、Python 3.12、Streamlit 1.69.0、httpx 0.29.0、Pillow 13.0.0、python-dotenv 1.2.5。

## 可重复的自动化测试

执行 `.venv/bin/python -m unittest discover -s tests -v`，共 24 项，全部通过。运行 `.venv/bin/python -m pip check` 未发现依赖冲突。

| 测试 | 结果 | 覆盖范围 |
| --- | --- | --- |
| [Prompt](tests/test_prompts.py) | 10 / 10 | 年龄边界、角色属性、卡片构图、参考图引导、穿搭展示、背景、自定义主题 |
| [模型与存储](tests/test_service.py) | 8 / 8 | HTTP 模拟、参考图编辑、错误与密钥脱敏、配置重载、透明输出、Seed、SQLite 持久化及分页 |
| [Streamlit 界面](tests/test_app.py) | 6 / 6 | 五类素材生成保存、切换模块和编辑恢复、重做和载入原图参数、批量替换、部分失败、缺少密钥时的按钮状态 |

## 浏览器实测

在 macOS 运行启动脚本，通过独立 Chrome 会话操作本机工作台。写入测试使用独立临时目录。

- 检查了 1440 × 950 和 1180 × 780 两种窗口尺寸。复测了姓名与性别更改、重置、载入示例和后续编辑，浏览器控件与实际 Prompt 一致。
- 演示模式选择透明背景生成一张 1024 × 1536 PNG，再次生成得到独立文件。检查到透明像素，浏览器下载内容与原文件相同。
- 多选短发和长发，下载 ZIP 并检查解压后的两张 1024 × 1024 PNG。顺序与选择顺序一致，内容与 SQLite 所索引文件逐字节一致。
- 从素材库载入参数，切换到 OpenAI，上传参考图，确认生成描述包含参考图引导。未配置密钥时生成按钮禁用。
- 打开正式工作台后确认图库未混入测试素材。重新切换眼睛、体型与发色，对应的默认构图分别是特写、全身和头像。

## 验证范围

未配置真实 OpenAI API Key。HTTP 客户端能连接官方接口，未认证查询返回 401。图片生成、参考图编辑的请求和响应使用 httpx MockTransport 验证，未进行付费生图。示例图来自内置 image_gen。Windows 启动脚本已检查，尚未在 Windows 实机运行。
