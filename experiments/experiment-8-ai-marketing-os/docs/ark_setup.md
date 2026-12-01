# 火山方舟可选接入

应用默认使用本地规则生成营销方案，不需要 API。配置火山方舟后，营销方案页会多出独立的方舟生成按钮；只有点击该按钮才会发起请求。

接口按火山方舟的 [OpenAI SDK 兼容方式](https://docs.volcengine.com/docs/ark/compatible-with-openai-sdk?lang=zh)调用。

## Streamlit Cloud 配置

在应用的“设置 → Secrets”中添加以下内容。密钥只放在 Secrets，不要写进代码、CSV、截图或 GitHub：

```toml
ARK_API_KEY = "火山方舟控制台生成的 API Key"
ARK_MODEL = "你的推理接入点 ID，例如 ep-..."
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
```

`ARK_MODEL` 填方舟控制台中已部署的推理接入点 ID。若控制台为你的服务提供了不同地域的 OpenAI 兼容 Base URL，可将其填入 `ARK_BASE_URL`。配置后保存并等待 Streamlit Cloud 重启。

## 数据与调用范围

请求只包含品牌档案、评论聚合统计、主题排名、竞品汇总和 A/B 测试汇总，不发送评论原文或个人信息。每个会话最多主动发起一次方舟请求；本地方案仍可随时使用。方舟生成内容属于待审核草案，发布前需人工核对事实、价格、优惠和合规要求。

若 API Key 曾出现在聊天、截图或代码中，请先在火山方舟控制台撤销并重新创建。
