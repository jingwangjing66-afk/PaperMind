from zhipuai import ZhipuAI
from dotenv import load_dotenv
import os
from retriever import vector_search

load_dotenv()
api_key = os.getenv("ZHIPU_API_KEY")
client = ZhipuAI(api_key=api_key)


def build_prompt(query, retrieved_chunks):
    """
    把检索到的内容和用户问题拼接成一个完整的提示词(Prompt)
    这一步叫 Prompt Engineering，设计得好不好直接影响回答质量
    """
    context_text = ""
    for chunk in retrieved_chunks:
        context_text += f"[来源：第{chunk['page']}页]\n{chunk['text']}\n\n"
    
    prompt = f"""你是一个严谨的论文问答助手。请严格根据下面提供的【参考资料】来回答用户的问题。

规则：
1. 只能使用参考资料中的信息回答，不能编造参考资料之外的内容
2. 如果参考资料中没有足够信息回答问题，必须明确说"根据现有资料无法回答这个问题"
3. 回答时，需要在相关内容后面标注来源页码，格式如：(来源：第X页)

【参考资料】
{context_text}

【用户问题】
{query}

请回答："""
    
    return prompt


def generate_answer(query, top_k=3):
    """
    完整的RAG流程：检索 + 生成
    """
    # 第一步：检索相关内容
    retrieved_chunks = vector_search(query, top_k=top_k)
    
    # 第二步：拼接Prompt
    prompt = build_prompt(query, retrieved_chunks)
    
    # 第三步：调用大模型生成回答
    response = client.chat.completions.create(
        model="glm-4-flash",
        messages=[
            {"role": "user", "content": prompt}
        ]
    )
    
    answer = response.choices[0].message.content
    
    return {
        "answer": answer,
        "sources": retrieved_chunks
    }


if __name__ == "__main__":
    test_query = "这篇论文用了什么方法来测量牛的体型？"
    
    result = generate_answer(test_query)
    
    print(f"问题: {test_query}\n")
    print(f"AI回答:\n{result['answer']}\n")
    print("=" * 60)
    print("参考来源：")
    for chunk in result["sources"]:
        print(f"  - 第{chunk['page']}页 (相似度距离: {chunk['distance']:.4f})")