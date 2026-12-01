# 后端 AI 营销方案配置

实验八的 AI 多方案功能只在服务器端调用 OpenAI 兼容接口。API 密钥不写入代码、不提交 GitHub，也不会放进 Streamlit 页面状态。

## Streamlit Cloud

在应用的 **Settings → Secrets** 中填写以下内容，然后重启应用：

```toml
OPENAI_API_KEY = "在服务商后台新建的密钥"
OPENAI_MODEL = "gpt-4o-mini"
OPENAI_BASE_URL = "https://api.openai.com/v1"
```

如果使用兼容 OpenAI Chat Completions 协议的其他服务，只需替换 `OPENAI_BASE_URL` 和 `OPENAI_MODEL`，密钥仍然只放在 Secrets 中。

## 页面行为

完成配置后，在“营销方案”标签中点击“生成多套 AI 营销方案”。每个会话最多发起一次请求，默认生成 3 套、最多 5 套方案。发送给模型的是品牌信息、聚合指标、竞品排行和 A/B 汇总，不发送消费者评论原文或个人信息。

AI 结果会标记为待人工审核草案。发布前必须核对事实、价格、优惠、渠道和校园合规要求。

## 密钥处理

密钥一旦出现在聊天、截图、日志或代码中，应立即在服务商后台撤销并重新生成。不要把密钥填入 CSV、JSON、`.py` 文件或 GitHub 仓库。
