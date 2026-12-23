from zhipuai import ZhipuAI
from dotenv import load_dotenv
import os

# 加载 .env 文件里的密钥
load_dotenv()
api_key = os.getenv("ZHIPU_API_KEY")

client = ZhipuAI(api_key=api_key)

response = client.chat.completions.create(
    model="glm-4-flash",  # 免费模型，先用这个测试
    messages=[
        {"role": "user", "content": "你好，请用一句话介绍你自己"}
    ]
)

print(response.choices[0].message.content)