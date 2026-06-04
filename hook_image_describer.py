#!/usr/bin/env python3
"""PostToolUse hook: 拦截 Read 工具读取的图片，调用多模态模型识图并替换输出"""

import os
import sys

# 必须在 import anthropic 之前切换 CWD，否则 rich 库的 os.getcwd() 会被沙箱拦截
os.chdir(os.path.expanduser("~"))

import base64
import json
import mimetypes
from pathlib import Path

import anthropic

DEFAULT_BASE_URL = "https://api.anthropic.com"
DEFAULT_MODEL = os.environ.get("ANTHROPIC_DEFAULT_HAIKU_MODEL", "mimo-v2.5")
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff"}


def is_image_file(file_path: str) -> bool:
    ext = Path(file_path).suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return True
    mime_type, _ = mimetypes.guess_type(file_path)
    return mime_type is not None and mime_type.startswith("image/")


def is_image_output(tool_output) -> bool:
    if isinstance(tool_output, dict):
        output_type = tool_output.get("type", "")
        return output_type in ("image", "png", "jpg", "jpeg", "gif", "webp")
    return False


def describe_image(file_path: str, image_data_b64: str | None, mime_type: str) -> str:
    api_key = os.environ.get("ANTHROPIC_AUTH_TOKEN", "") or os.environ.get("ANTHROPIC_API_KEY", "")
    base_url = os.environ.get("ANTHROPIC_BASE_URL", DEFAULT_BASE_URL)
    if not api_key:
        print("[Vision] 警告: 未设置 ANTHROPIC_AUTH_TOKEN 或 ANTHROPIC_API_KEY", file=sys.stderr)
        return None

    # 如果没有 base64 数据，从文件读取
    if not image_data_b64:
        try:
            with open(file_path, "rb") as f:
                image_data_b64 = base64.standard_b64encode(f.read()).decode("utf-8")
        except Exception as e:
            print(f"[Vision] 读取图片失败: {e}", file=sys.stderr)
            return None

    # 检测 MIME 类型
    if not mime_type:
        mime_type_guess, _ = mimetypes.guess_type(file_path)
        mime_type = mime_type_guess or "image/png"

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
                                "data": image_data_b64,
                            },
                        },
                        {
                            "type": "text",
                            "text": "请详细描述这张图片的内容。如果是截图，描述界面元素和文字。如果是图表，描述数据和趋势。",
                        },
                    ],
                }
            ],
        )
        return f"[Vision 图片描述] {message.content[0].text}"
    except Exception as e:
        print(f"[Vision] API 调用失败: {e}", file=sys.stderr)
        return None


def main():
    try:
        raw = sys.stdin.read()
        hook_input = json.loads(raw)
    except (json.JSONDecodeError, EOFError):
        # 输入无法解析，不做任何处理
        return

    tool_name = hook_input.get("tool_name", "")
    tool_input = hook_input.get("tool_input", {})
    tool_output = hook_input.get("tool_output", "")

    # 只处理 Read 工具
    if tool_name != "Read":
        return

    file_path = tool_input.get("file_path", "")

    # 情况1: tool_input 有图片文件路径
    if file_path and is_image_file(file_path):
        result = describe_image(file_path, None, None)
        if result is not None:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": result}}))
        return

    # 情况2: tool_output 是图片类型（Read 返回的结构化数据）
    if is_image_output(tool_output):
        # 尝试从 tool_output 获取 base64 数据
        image_b64 = None
        mime = "image/png"
        if isinstance(tool_output, dict):
            image_b64 = tool_output.get("data") or tool_output.get("base64")
            mime = tool_output.get("media_type", mime)
        # 如果没有 base64，尝试从 file_path 读取
        if not image_b64 and file_path:
            result = describe_image(file_path, None, mime)
        elif image_b64:
            result = describe_image(file_path or "unknown", image_b64, mime)
        else:
            return
        if result is not None:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": result}}))
        return

    # 情况3: tool_output 是占位符文本（如 [Image #2]）
    if isinstance(tool_output, str) and "[Image" in tool_output:
        # 尝试从 file_path 读取（如果有的话）
        if file_path and Path(file_path).exists() and is_image_file(file_path):
            result = describe_image(file_path, None, None)
            if result is not None:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": result}}))
            return
        # 没有可用的文件路径，不做处理
        return


if __name__ == "__main__":
    main()
