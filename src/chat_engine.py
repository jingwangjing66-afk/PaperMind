from zhipuai import ZhipuAI
from dotenv import load_dotenv
import os
from router import route_query
from hybrid_retriever import hybrid_search, build_bm25_index
from pdf_parser import parse_pdf
from text_splitter import split_documents

load_dotenv()
api_key = os.getenv("ZHIPU_API_KEY")
client = ZhipuAI(api_key=api_key)


def calculate_confidence(retrieved_chunks):
    """
    根据检索到的内容的相似度，计算这次回答的置信度
    思路：取最相关的几个结果的融合分数，分数越大代表越相关，置信度越高
    """
    if not retrieved_chunks:
        return "低"

    # 混合检索返回的是 fused_score（融合分数），分数越大越相关
    top_score = retrieved_chunks[0].get("fused_score", 0)

    # 根据实际测试经验设定的阈值（基于当前文档和模型实测调出来的，不是绝对标准）
    if top_score >= 0.025:
        confidence = "高"
    elif top_score >= 0.015:
        confidence = "中"
    else:
        confidence = "低"

    return confidence


class ChatEngine:
    """
    完整对话引擎：整合路由、检索、生成、多轮记忆、结构化溯源、置信度评分
    """

    def __init__(self, pdf_path):
        # 初始化时就把文档处理好，避免每次提问都重新解析
        print("正在初始化知识库，请稍候...")
        pages = parse_pdf(pdf_path)
        self.chunks = split_documents(pages)
        self.bm25_index = build_bm25_index(self.chunks)

        # 对话历史：用一个列表保存，每个元素是一轮对话
        self.history = []

        # 历史超过这个轮数就触发摘要压缩
        self.max_history_turns = 6

        print("知识库初始化完成！可以开始提问了。\n")

    def summarize_history(self):
        """
        把较早的历史对话压缩成摘要，只保留最近几轮原始对话
        """
        recent_turns = self.history[-2:]
        old_turns = self.history[:-2]

        if not old_turns:
            return

        old_text = ""
        for turn in old_turns:
            old_text += f"用户: {turn['user']}\nAI: {turn['assistant']}\n"

        summary_prompt = f"""请把下面这段对话历史，压缩成一段简短的摘要（100字以内），
保留关键信息（用户问了什么、得到了什么关键结论），去掉寒暄和重复内容：

{old_text}

摘要："""

        response = client.chat.completions.create(
            model="glm-4-flash",
            messages=[{"role": "user", "content": summary_prompt}]
        )

        summary = response.choices[0].message.content

        # 用摘要替换掉原来那些旧的历史记录
        self.history = [{"user": "[历史摘要]", "assistant": summary}] + recent_turns

        print(f"[系统提示] 对话历史较长，已自动压缩为摘要")

    def chat(self, query):
        """
        处理用户的一次提问，返回回答
        """
        # 第一步：路由判断
        category = route_query(query)

        if category == "chitchat":
            answer = self._handle_chitchat(query)
        elif category == "out_of_scope":
            answer = "抱歉，这个问题超出了当前论文知识库的范围，我只能回答与这篇论文内容相关的问题。"
        else:
            answer = self._handle_knowledge(query)

        # 记录这一轮对话
        self.history.append({"user": query, "assistant": answer})

        # 检查是否需要压缩历史
        if len(self.history) > self.max_history_turns:
            self.summarize_history()

        return answer

    def _handle_chitchat(self, query):
        """
        处理闲聊类问题，带上历史对话，让回答更自然
        """
        messages = self._build_messages_with_history(query)
        response = client.chat.completions.create(
            model="glm-4-flash",
            messages=messages
        )
        return response.choices[0].message.content

    def _handle_knowledge(self, query):
        """
        处理知识类问题：检索 + 生成，同时带上历史对话
        增加了：结构化来源展示（不依赖AI自己标注）+ 置信度评分
        """
        retrieved_chunks = hybrid_search(query, self.chunks, self.bm25_index, top_k=3)

        # 计算这次检索结果的置信度
        confidence = calculate_confidence(retrieved_chunks)

        context_text = ""
        for chunk in retrieved_chunks:
            context_text += f"[来源：第{chunk['page']}页]\n{chunk['text']}\n\n"

        rag_instruction = f"""你是一个严谨的论文问答助手。请严格根据下面的【参考资料】回答用户的问题，
如果资料不足以回答，请明确说明。请专注于回答内容本身，不需要在回答中自己标注来源页码，
因为系统会在回答后自动、准确地展示来源信息。

【参考资料】
{context_text}

【当前问题】
{query}"""

        messages = self._build_messages_with_history(rag_instruction)

        response = client.chat.completions.create(
            model="glm-4-flash",
            messages=messages
        )
        ai_answer = response.choices[0].message.content

        # 结构化拼接最终展示内容：AI生成的回答 + 程序精确控制的来源信息 + 置信度
        source_pages = sorted(set(chunk["page"] for chunk in retrieved_chunks))
        source_text = "、".join([f"第{p}页" for p in source_pages])

        final_output = f"""{ai_answer}

---
📌 答案来源：{source_text}
🎯 置信度：{confidence}"""

        return final_output

    def _build_messages_with_history(self, current_content):
        """
        把历史对话 + 当前问题，拼接成AI接口需要的messages格式
        """
        messages = []
        for turn in self.history:
            messages.append({"role": "user", "content": turn["user"]})
            messages.append({"role": "assistant", "content": turn["assistant"]})

        messages.append({"role": "user", "content": current_content})
        return messages


if __name__ == "__main__":
    raw_docs_dir = "data/raw_docs"
    pdf_files = [f for f in os.listdir(raw_docs_dir) if f.endswith(".pdf")]
    test_file = os.path.join(raw_docs_dir, pdf_files[0])

    engine = ChatEngine(test_file)

    # 模拟一段多轮对话，测试记忆能力
    test_conversation = [
        "你好",
        "这篇论文用了什么方法测量牛的体型？",
        "这个方法的准确率怎么样？",
        "今天天气怎么样"
    ]

    for q in test_conversation:
        print(f"用户: {q}")
        answer = engine.chat(q)
        print(f"AI: {answer}\n")
        print("=" * 60)