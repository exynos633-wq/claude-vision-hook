#!/usr/bin/env python3.11
"""Vision MCP Server - 通过多模态模型识别图片"""

import asyncio
import base64
import mimetypes
import os
import sys
from pathlib import Path

import anthropic
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

DEFAULT_BASE_URL = "https://api.anthropic.com"
DEFAULT_MODEL = os.environ.get("ANTHROPIC_DEFAULT_HAIKU_MODEL", "mimo-v2.5")

server = Server("vision")


@server.list_tools()
async def list_tools():
    return [
        Tool(
            name="describe_image",
            description=(
                "识别并描述图片内容。传入图片文件的绝对路径，返回图片的文字描述。"
                "支持 PNG、JPEG、GIF、WebP 格式。"
                "当当前模型不支持多模态（无法直接看图）时，使用此工具获取图片描述。"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "image_path": {
                        "type": "string",
                        "description": "图片文件的绝对路径",
                    },
                    "prompt": {
                        "type": "string",
                        "description": "可选的提示词，指导如何描述图片（默认：详细描述图片内容）",
                        "default": "请详细描述这张图片的内容。",
                    },
                },
                "required": ["image_path"],
            },
        )
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    if name != "describe_image":
        return [TextContent(type="text", text=f"未知工具: {name}")]

    image_path = arguments["image_path"]
    prompt = arguments.get("prompt", "请详细描述这张图片的内容。")

    path = Path(image_path)
    if not path.exists():
        return [TextContent(type="text", text=f"错误: 文件不存在 - {image_path}")]

    mime_type, _ = mimetypes.guess_type(str(path))
    if not mime_type or not mime_type.startswith("image/"):
        return [TextContent(type="text", text=f"错误: 不是支持的图片格式 - {image_path} (检测到: {mime_type})")]

    try:
        with open(path, "rb") as f:
            image_data = base64.standard_b64encode(f.read()).decode("utf-8")
    except Exception as e:
        return [TextContent(type="text", text=f"错误: 读取文件失败 - {e}")]

    api_key = os.environ.get("ANTHROPIC_AUTH_TOKEN", "") or os.environ.get("ANTHROPIC_API_KEY", "")
    base_url = os.environ.get("ANTHROPIC_BASE_URL", DEFAULT_BASE_URL)

    if not api_key:
        return [TextContent(type="text", text="错误: 未设置 ANTHROPIC_AUTH_TOKEN 或 ANTHROPIC_API_KEY 环境变量")]

    client = anthropic.Anthropic(api_key=api_key, base_url=base_url)

    try:
        message = client.messages.create(
            model=DEFAULT_MODEL,
            max_tokens=2048,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": mime_type,
                                "data": image_data,
                            },
                        },
                        {
                            "type": "text",
                            "text": prompt,
                        },
                    ],
                }
            ],
        )
        description = message.content[0].text
        return [TextContent(type="text", text=description)]
    except Exception as e:
        return [TextContent(type="text", text=f"错误: API 调用失败 - {e}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
