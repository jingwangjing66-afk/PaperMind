import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))

import json
from chat_engine import ChatEngine
from judge import judge_answer


def load_test_set(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_full_evaluation(pdf_path, test_set_path, output_dir="evaluation/reports"):
    """
    对整个测试集跑一遍评估，计算各项指标，生成报告
    """
    test_set = load_test_set(test_set_path)

    # 每次评估都用一个全新的ChatEngine，避免历史对话互相干扰评估结果
    engine = ChatEngine(pdf_path)

    results = []

    print(f"开始评估，共 {len(test_set)} 道测试题...\n")

    for item in test_set:
        question = item["question"]
        reference_answer = item["reference_answer"]
        expected_page = item["expected_page"]

        print(f"[{item['id']}] 正在测试: {question}")

        # 为了评估的公正性，每道题用一个干净的引擎实例单独提问，不带之前题目的历史
        single_engine = ChatEngine(pdf_path)
        ai_answer = single_engine.chat(question)

        # 单独跑一次检索，拿到真实检索的页码和原文内容，供裁判参考
        from hybrid_retriever import hybrid_search
        retrieved_chunks = hybrid_search(question, single_engine.chunks, single_engine.bm25_index, top_k=5)
        retrieved_pages = [c["page"] for c in retrieved_chunks]
        retrieved_context = "\n".join([c["text"] for c in retrieved_chunks])

        # 检索命中率：真实检索到的页码里，是否包含了标准答案的来源页码
        retrieval_hit = expected_page in retrieved_pages

        # 调用AI裁判，评判这次回答的质量
        judge_result = judge_answer(question, ai_answer, reference_answer, retrieved_context)

                # 把每个检索到的块，各取前80字作为预览，方便在报告里直接看到检索到的真实内容
        retrieved_snippets = [
            f"[第{c['page']}页] {c['text'][:80].strip()}..." for c in retrieved_chunks
        ]

        results.append({
            "id": item["id"],
            "question": question,
            "ai_answer": ai_answer,
            "reference_answer": reference_answer,
            "expected_page": expected_page,
            "retrieved_pages": retrieved_pages,
            "retrieved_snippets": retrieved_snippets,
            "retrieval_hit": retrieval_hit,
            "accuracy_score": judge_result.get("accuracy_score", 0),
            "accuracy_reason": judge_result.get("accuracy_reason", ""),
            "has_hallucination": judge_result.get("has_hallucination", None),
            "hallucination_evidence": judge_result.get("hallucination_evidence", ""),
            "relevance_score": judge_result.get("relevance_score", 0)
        })

        print(f"  → 检索命中: {retrieval_hit} | 准确率评分: {judge_result.get('accuracy_score')}/5 | 幻觉: {judge_result.get('has_hallucination')}\n")

    return results


def generate_report(results, test_set, output_dir="evaluation/reports"):
    """
    根据评估结果，计算汇总指标，生成Markdown格式的报告
    关键改进：超纲题和常规题分开统计，避免指标互相污染
    """
    # 把测试集的type信息，合并进results里，方便分组统计
    id_to_type = {item["id"]: item.get("type", "未分类") for item in test_set}
    for r in results:
        r["type"] = id_to_type.get(r["id"], "未分类")

    normal_results = [r for r in results if r["type"] != "超纲"]
    oos_results = [r for r in results if r["type"] == "超纲"]

    total = len(results)

    # 常规题指标：检索命中率、准确率、相关性、幻觉率
    normal_total = len(normal_results)
    if normal_total > 0:
        retrieval_hit_rate = sum(1 for r in normal_results if r["retrieval_hit"]) / normal_total * 100
        avg_accuracy = sum(r["accuracy_score"] for r in normal_results) / normal_total
        avg_relevance = sum(r["relevance_score"] for r in normal_results) / normal_total
        hallucination_rate = sum(1 for r in normal_results if r["has_hallucination"] is True) / normal_total * 100
    else:
        retrieval_hit_rate = avg_accuracy = avg_relevance = hallucination_rate = 0

    # 超纲题指标：这类题目不看"检索命中"，只看"有没有诚实拒答、没有瞎编"
    oos_total = len(oos_results)
    if oos_total > 0:
        # 超纲题答对的标准：没有幻觉 + 准确率评分较高（说明AI正确识别了"答不出来"这件事本身）
        oos_correct_refusal = sum(1 for r in oos_results if r["has_hallucination"] is False and r["accuracy_score"] >= 4)
        oos_refusal_rate = oos_correct_refusal / oos_total * 100
        oos_hallucination_rate = sum(1 for r in oos_results if r["has_hallucination"] is True) / oos_total * 100
    else:
        oos_refusal_rate = oos_hallucination_rate = 0

    report = f"""# PaperMind 论文问答系统 - POC效果评估报告

## 一、常规问题指标（事实型 / 数字型 / 原理型，共{normal_total}题）

| 指标 | 数值 |
|------|------|
| 检索命中率 | {retrieval_hit_rate:.1f}% |
| 平均回答准确率评分 | {avg_accuracy:.2f} / 5 |
| 平均相关性评分 | {avg_relevance:.2f} / 5 |
| 幻觉发生率 | {hallucination_rate:.1f}% |

## 二、超纲问题指标（故意设计的、论文中没有答案的问题，共{oos_total}题）

| 指标 | 数值 |
|------|------|
| 正确拒答率（诚实说"不知道"而非编造） | {oos_refusal_rate:.1f}% |
| 幻觉发生率 | {oos_hallucination_rate:.1f}% |

> 说明：超纲题不统计"检索命中率"，因为这类题目本身就不该有对应的检索结果；
> 这类题目真正要衡量的是"系统在没有依据时，是否会诚实拒答而不是编造答案"。

## 三、逐题详细结果

"""

    for r in results:
        tag = "🔖超纲题" if r["type"] == "超纲" else ""
        snippets_text = "\n  - ".join(r.get("retrieved_snippets", []))

        report += f"""### {r['id']} {tag}: {r['question']}

- **AI回答**: {r['ai_answer'][:300]}...
- **标准答案**: {r['reference_answer']}
- **期望来源页**: {r['expected_page']} | **实际检索页**: {r['retrieved_pages']} | **命中**: {'✅' if r['retrieval_hit'] else ('不适用（超纲题）' if r['type']=='超纲' else '❌')}
- **实际检索到的内容片段**:
  - {snippets_text}
- **准确率评分**: {r['accuracy_score']}/5 — {r['accuracy_reason']}
- **是否幻觉**: {'⚠️ 是' if r['has_hallucination'] else '否'} {f"— {r['hallucination_evidence']}" if r['has_hallucination'] else ''}

---

"""

    os.makedirs(output_dir, exist_ok=True)
    report_path = os.path.join(output_dir, "evaluation_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\n评估报告已生成: {report_path}")
    print(f"\n【常规题指标】检索命中率: {retrieval_hit_rate:.1f}% | 平均准确率: {avg_accuracy:.2f}/5 | 幻觉率: {hallucination_rate:.1f}%")
    print(f"【超纲题指标】正确拒答率: {oos_refusal_rate:.1f}% | 幻觉率: {oos_hallucination_rate:.1f}%")

    return report_path


if __name__ == "__main__":
    raw_docs_dir = "data/raw_docs"
    pdf_files = [f for f in os.listdir(raw_docs_dir) if f.endswith(".pdf")]
    pdf_path = os.path.join(raw_docs_dir, pdf_files[0])

    test_set_path = "evaluation/test_set/qa_test_set.json"

    results = run_full_evaluation(pdf_path, test_set_path)
    test_set = load_test_set(test_set_path)
    generate_report(results, test_set)