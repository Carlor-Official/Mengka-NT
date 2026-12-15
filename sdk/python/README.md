# Mengka 统一 Python SDK (`mengka-sdk` v3.1.0)

Mengka 统一插件协议 **v3.1** 的官方 Python SDK，一套代码同时驱动 **官方机器人（WebSocket / Webhook）**、**安卓** 与 **Linux** 三平台账号，完整支持 **正向 WS / 反向 WS / HTTP / 托管 IPC (`native-ipc-v1`)** 四种通信方式。

## 安装

```bash
# HTTP 与托管 IPC 模式零外部依赖：
pip install -e ./sdk/python

# 如需正向/反向 WebSocket 模式：
pip install -e "./sdk/python[ws]"
```

## 快速示例（一份代码通吃官方机器人 + 安卓 + Linux）

```python
import asyncio
from mengka_sdk import create_api

async def main():
    api = create_api(
        url="ws://127.0.0.1:3001/",
        token="your-plugin-token",
        name="demo-bot",
        version="1.0.0",
        author="developer",
        permissions={
            "group_message": True,
            "friend_message": True,
            "official_interaction": True,
        },
    )

    @api.on("group_message")
    async def on_group(event):
        text = (event.get("raw_message") or event.get("alt_message") or "").strip()
        if text == "/ping":
            # 自动识别官方机器人(自动维护 msg_id/msg_seq -> ob_send_message) 与安卓/Linux(send_group_msg)
            await api.reply(event, "pong!")

    await api.connect()
    # 直接调用 QQ 官方机器人 API v2 (v1.55.0，含 2026-12-11 查询群公告列表)：
    announces = await api.ob_get_group_announces(self_id=102000001, scope="group", target="GROUP_OPENID")
    print(announces)
    await asyncio.Future()

asyncio.run(main())
```
