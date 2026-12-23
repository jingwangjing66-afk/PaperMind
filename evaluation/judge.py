import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))

from zhipuai import ZhipuAI
from dotenv import load_dotenv
import json

load_dotenv()
api_key = os.getenv("ZHIPU_API_KEY")
client = ZhipuAI(api_key=api_key)


def judge_answer(question, ai_answer, reference_answer, retrieved_context):
    """
    用AI裁判评判一次回答的质量。
    结构化评分标准 + 要求给出判断依据，降低"AI评判AI"的不可靠性。
    """
    judge_prompt = f"""你是一个严格、客观的AI问答质量评判员。请根据以下信息，对AI的回答进行评估。

【原始问题】
{question}

【标准答案】（供参考，不要求AI回答逐字一致，只要语义命中核心要点）
{reference_answer}

【AI实际检索到的原文内容】（用于判断是否有幻觉）
{retrieved_context}

【AI的实际回答】
{ai_answer}

请按以下三个维度评估，并严格按照JSON格式输出，不要有任何多余文字：

{{
  "accuracy_score": 1-5的整数，表示回答是否命中了标准答案的核心要点（5=完全命中，1=完全没命中或答非所问）,
  "accuracy_reason": "简短说明打这个分的具体依据，引用标准答案或AI回答中的关键信息",
  "has_hallucination": true或false，表示AI的回答中是否包含了【检索到的原文内容】里找不到依据的信息,
  "hallucination_evidence": "如果有幻觉，具体指出AI回答中哪句话在原文里找不到依据；如果没有幻觉，填'无'",
  "relevance_score": 1-5的整数，表示回答是否切题，有没有答非所问
}}"""

    response = client.chat.completions.create(
        model="glm-4-flash",
        messages=[{"role": "user", "content": judge_prompt}],
        temperature=0.1
    )

    result_text = response.choices[0].message.content.strip()

    # AI有时会在JSON外面包一层markdown代码块标记，这里做个清理
    result_text = result_text.replace("```json", "").replace("```", "").strip()

    try:
        result = json.loads(result_text)
    except json.JSONDecodeError:
        # 如果AI裁判输出的格式不规范，解析失败时的兜底处理
        result = {
            "accuracy_score": 0,
            "accuracy_reason": "评判AI输出格式异常，无法解析，建议人工复核",
            "has_hallucination": None,
            "hallucination_evidence": "无法判断",
            "relevance_score": 0
        }

    return result


if __name__ == "__main__":
    # 单独测试一下裁判模块好不好用
    test_result = judge_answer(
        question="这篇论文用了什么方法测量牛的体型？",
        ai_answer="论文使用了点云切片、轮廓提取等技术，将牛分成七个部分进行测量。",
        reference_answer="论文结合了密度测量、点云切片、轮廓提取和点云修复等技术，将牛的身体分割成七个部分来测量体型关键点",
        retrieved_context="combines density measurement, point cloud slicing, contour extraction, point cloud restoration... into seven parts"
    )

    print(json.dumps(test_result, ensure_ascii=False, indent=2))