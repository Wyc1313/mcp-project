# -*- coding: utf-8 -*-
import sys
import re
import asyncio
from mcp.server import Server
from mcp.server.models import InitializationOptions
import mcp.server.stdio
import mcp.types as types

# 将 stderr 重定向到 stdout 以便捕获（可选）
sys.stderr = sys.stderr

server = Server("chinese-counter")

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="count_chinese_chars",
            description="统计一段文本中的中文字符数量（不包括标点、数字、英文字母、空格）",
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "需要统计的文本",
                    },
                },
                "required": ["text"],
            },
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name == "count_chinese_chars":
        text = arguments.get("text", "")
        chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
        count = len(chinese_chars)
        return [types.TextContent(type="text", text=str(count))]
    else:
        raise ValueError(f"Unknown tool: {name}")

async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="chinese-counter",
                server_version="1.0.0",
                # 显式声明 capabilities，避免自动推断失败
                capabilities=types.ServerCapabilities(
                    tools=types.ToolsCapability(list_changed=False)
                )
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())