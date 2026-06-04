# Claude Code Vision Hook & MCP Server

为 Claude Code 添加图片识别能力的 PostToolUse Hook 和 MCP Server。当 Claude 读取图片文件时，自动调用多模态模型生成图片描述。

## 功能

- **PostToolUse Hook**: 拦截 `Read` 工具读取的图片，调用多模态 API 生成描述，替换输出
- **MCP Server**: 提供 `describe_image` 工具，可手动调用识图

## 安装

### 1. 复制文件

```bash
cp hook_image_describer.py server.py ~/.claude/mcp-servers/vision/
```

### 2. 配置环境变量

在 `~/.claude/settings.json` 的 `env` 块中添加：

```json
{
  "env": {
    "ANTHROPIC_AUTH_TOKEN": "your-api-token",
    "ANTHROPIC_BASE_URL": "https://api.anthropic.com",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-4-5-20251001"
  }
}
```

> 如果使用兼容 Anthropic API 的第三方服务，修改 `ANTHROPIC_BASE_URL` 即可。

### 3. 注册 Hook

在 `~/.claude/settings.json` 的 `hooks` 块中添加：

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Read",
        "hooks": [
          {
            "type": "command",
            "command": "python3",
            "args": ["~/.claude/mcp-servers/vision/hook_image_describer.py"],
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

### 4. 安装依赖

```bash
pip install anthropic
```

## 工作原理

1. 当 Claude 使用 `Read` 工具读取图片文件（png/jpg/gif/webp 等）时，PostToolUse Hook 触发
2. Hook 读取图片文件，编码为 base64，调用配置的多模态模型 API
3. 模型返回图片描述，通过 `additionalContext` 注入到 Claude 的上下文中
4. Claude 获得图片内容的文字描述

## 配置说明

| 环境变量 | 说明 | 默认值 |
|---------|------|--------|
| `ANTHROPIC_AUTH_TOKEN` | API 认证令牌 | - |
| `ANTHROPIC_API_KEY` | API 密钥（备选） | - |
| `ANTHROPIC_BASE_URL` | API 端点地址 | `https://api.anthropic.com` |
| `ANTHROPIC_DEFAULT_HAIKU_MODEL` | 识图使用的模型 | `claude-haiku-4-5-20251001` |

## 支持的图片格式

`.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.bmp`, `.tiff`

## 许可

MIT
