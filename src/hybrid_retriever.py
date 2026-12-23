from retriever import vector_search
from bm25_retriever import build_bm25_index, bm25_search
from pdf_parser import parse_pdf
from text_splitter import split_documents
import os


def reciprocal_rank_fusion(vector_results, bm25_results, k=60, top_k=3):
    """
    RRF融合：把向量检索和BM25检索的两份排名结果融合成一份
    k=60 是业界常用的经验值，让排名差异不会过于极端
    """
    fused_scores = {}
    chunk_info = {}

    for rank, chunk in enumerate(vector_results):
        chunk_id = chunk["chunk_id"]
        score = 1 / (k + rank + 1)
        fused_scores[chunk_id] = fused_scores.get(chunk_id, 0) + score
        chunk_info[chunk_id] = chunk

    for rank, chunk in enumerate(bm25_results):
        chunk_id = chunk["chunk_id"]
        score = 1 / (k + rank + 1)
        fused_scores[chunk_id] = fused_scores.get(chunk_id, 0) + score
        chunk_info[chunk_id] = chunk

    sorted_chunks = sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)

    final_results = []
    for chunk_id, fused_score in sorted_chunks[:top_k]:
        info = chunk_info[chunk_id]
        final_results.append({
            "chunk_id": chunk_id,
            "text": info["text"],
            "page": info["page"],
            "fused_score": fused_score
        })

    return final_results


def contains_chinese(text):
    """
    判断文本里是否包含中文字符。
    比通用的langdetect库更适合"中文 vs 非中文"这种二元判断场景，
    尤其是短文本时langdetect容易误判（比如把中文短句判断成韩语）。
    """
    return any('\u4e00' <= char <= '\u9fff' for char in text)


def hybrid_search(query, chunks, bm25_index, top_k=3, retrieve_k=5):
    """
    完整的混合检索流程
    增加了语言一致性检测：如果问题和文档语言不一致，BM25会失效，此时自动降级为纯向量检索
    """
    vector_results = vector_search(query, top_k=retrieve_k)

    query_is_chinese = contains_chinese(query)
    doc_is_chinese = contains_chinese(chunks[0]["text"][:200])

    if query_is_chinese != doc_is_chinese:
        query_lang_label = "中文" if query_is_chinese else "非中文"
        doc_lang_label = "中文" if doc_is_chinese else "非中文"
        print(f"[系统提示] 检测到问题语言({query_lang_label})与文档语言({doc_lang_label})不一致，"
              f"BM25关键词检索在跨语言场景下失效，已自动降级为纯向量检索")
        return [
            {
                "chunk_id": r["chunk_id"],
                "text": r["text"],
                "page": r["page"],
                "fused_score": 1 / (60 + i + 1)
            }
            for i, r in enumerate(vector_results[:top_k])
        ]

    bm25_results = bm25_search(query, chunks, bm25_index, top_k=retrieve_k)
    final_results = reciprocal_rank_fusion(vector_results, bm25_results, top_k=top_k)

    return final_results


if __name__ == "__main__":
    raw_docs_dir = "data/raw_docs"
    pdf_files = [f for f in os.listdir(raw_docs_dir) if f.endswith(".pdf")]
    test_file = os.path.join(raw_docs_dir, pdf_files[0])

    pages = parse_pdf(test_file)
    chunks = split_documents(pages)
    bm25_index = build_bm25_index(chunks)

    test_query = "论文里对分割网络做了哪些改进？"

    print(f"问题: {test_query}\n")
    print("=" * 70)

    print("\n【方式1】纯向量检索：\n")
    v_results = vector_search(test_query, top_k=3)
    for i, r in enumerate(v_results):
        print(f"  第{i+1}名: 第{r['page']}页 - {r['text'][:60]}...")

    print("\n【方式2】纯BM25检索：\n")
    b_results = bm25_search(test_query, chunks, bm25_index, top_k=3)
    for i, r in enumerate(b_results):
        print(f"  第{i+1}名: 第{r['page']}页 - {r['text'][:60]}...")

    print("\n【方式3】混合检索（RRF融合）：\n")
    h_results = hybrid_search(test_query, chunks, bm25_index, top_k=3)
    for i, r in enumerate(h_results):
        print(f"  第{i+1}名: 第{r['page']}页 - {r['text'][:60]}...")

    print("\n" + "=" * 70)