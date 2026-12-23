from zhipuai import ZhipuAI
from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv("ZHIPU_API_KEY")
client = ZhipuAI(api_key=api_key)


def route_query(query):
    """
    用AI判断用户问题属于哪一类：
    - chitchat: 闲聊（你好、你是谁这类）
    - out_of_scope: 明显超出知识库范围（问天气、写诗、聊无关话题）
    - knowledge: 需要查文档才能回答的问题
    """
    routing_prompt = f"""你是一个问题分类器。请判断下面这个用户问题属于哪一类，只回答分类名称，不要任何多余的解释。

分类标准：
- chitchat: 简单的打招呼、寒暄、问AI是谁、测试性质的话（如"你好""在吗""你是谁""测试一下"）
- out_of_scope: 和学术论文内容完全无关的问题（如问天气、写诗、讲笑话、问其他领域的知识）
- knowledge: 需要查阅论文文档内容才能回答的问题（涉及论文的方法、实验、结论、数据等）

用户问题：{query}

请只回答以下三个词中的一个：chitchat / out_of_scope / knowledge"""

    response = client.chat.completions.create(
        model="glm-4-flash",
        messages=[{"role": "user", "content": routing_prompt}],
        temperature=0.1  # 分类任务需要稳定输出，温度调低
    )

    result = response.choices[0].message.content.strip().lower()

    # 做一下容错处理，防止AI回答格式不规范
    if "chitchat" in result:
        return "chitchat"
    elif "out_of_scope" in result or "out-of-scope" in result:
        return "out_of_scope"
    else:
        return "knowledge"


if __name__ == "__main__":
    test_queries = [
        "你好",
        "今天北京天气怎么样",
        "这篇论文用了什么方法测量牛的体型",
        "你是谁",
        "帮我写一首关于春天的诗"
    ]

    for q in test_queries:
        category = route_query(q)
        print(f"问题: {q}")
        print(f"  → 分类结果: {category}")
        print("-" * 50)