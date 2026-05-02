# AI Multi-Tool API

AI文本/图片/视频处理API，可上架RapidAPI变现。

## 功能

| 模块 | 接口 | 说明 |
|------|------|------|
| 文本 | POST /api/v1/text/generate | AI文本生成 |
| 文本 | POST /api/v1/text/summarize | 文本摘要 |
| 文本 | POST /api/v1/text/translate | 多语言翻译 |
| 文本 | POST /api/v1/text/sentiment | 情感分析 |
| 图片 | POST /api/v1/image/generate | AI图片生成(DALL-E) |
| 图片 | POST /api/v1/image/describe | 图片描述/OCR |
| 图片 | POST /api/v1/image/style-transfer | 风格转换(SD) |
| 视频 | POST /api/v1/video/transcribe | 音视频转录(Whisper) |
| 视频 | POST /api/v1/video/subtitle | 字幕生成(SRT/VTT) |
| 视频 | POST /api/v1/video/summarize-video | 视频内容摘要 |

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入你的API Key

# 3. 本地启动
python main.py

# 4. 访问文档
# http://localhost:8000/docs
```

## Docker部署

```bash
docker-compose up -d
```

## 部署到RapidAPI

1. 注册 [RapidAPI Provider](https://provider.rapidapi.com/)
2. 创建新API项目，填写基本信息
3. 将服务部署到公网（推荐：Railway/Fly.io/Render）
4. 在RapidAPI后台配置Base URL指向你的服务
5. 设置RAPIDAPI_PROXY_SECRET环境变量
6. 使用 main_rapidapi.py 作为入口（已内置RapidAPI验证）
7. 定义定价计划（Free/Basic/Pro）
8. 提交审核，通过后上线

## 变现模式

| 方案 | 定价 | 适合 |
|------|------|------|
| Free | 100次/月 | 吸引用户 |
| Basic | $9.99/月 1000次 | 个人用户 |
| Pro | $29.99/月 5000次 | 中小企业 |
| Ultra | $99.99/月 无限 | 大量调用 |

你的成本（OpenAI API）：约$0.15/1K tokens，Basic用户1000次调用成本约$2-5，利润率60-80%。

## 项目结构

```
ai-multi-tool-api/
├── main.py              # 本地开发入口
├── main_rapidapi.py     # RapidAPI部署入口
├── requirements.txt     # Python依赖
├── Dockerfile           # Docker构建
├── docker-compose.yml   # Docker编排
├── .env.example         # 环境变量模板
├── routers/
│   ├── __init__.py
│   ├── text.py          # 文本处理路由
│   ├── image.py         # 图片处理路由
│   └── video.py         # 视频处理路由
└── README.md
```
