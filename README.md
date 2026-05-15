# Douyin Lead Assistant

合规版抖音行业视频与评论线索分析助手。

设计边界：
- 支持用户本人登录浏览器后，由系统辅助打开搜索页、整理视频链接、分析评论文本。
- 评论内容建议通过人工复制/导出、官方授权接口、企业号/广告/留资来源导入。
- 默认不实现批量关注、批量私信、绕过登录/验证码/滑块/风控、采集非授权个人资料。

快速开始：

```bash
cd /root/douyin-lead-assistant
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m douyin_lead_assistant.cli keywords "财税代理 公司注册 报税"
python -m douyin_lead_assistant.cli analyze-comments examples/comments.txt --direction "财税代理 公司注册 报税"
```

打开抖音搜索页：

```bash
python -m douyin_lead_assistant.cli search-url "财税代理"
```

浏览器辅助模式需要 Playwright：

```bash
playwright install chromium
python -m douyin_lead_assistant.cli browser-search "财税代理" --user-data-dir ./browser-profile
```

首次运行会打开浏览器，你手动完成登录。之后工具只打开搜索页并尝试从页面里提取公开视频链接，不做自动关注/私信。

输出文件默认保存在：

```text
/root/douyin-lead-assistant/output/
```
