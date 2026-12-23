import jieba
from stopwords import filter_stopwords
from rank_bm25 import BM25Okapi
from pdf_parser import parse_pdf
from text_splitter import split_documents
import os


def build_bm25_index(chunks):
    """
    用所有文本块构建一个BM25索引
    """
    # 第一步：把每个块的文字先分词（中文需要）
    tokenized_corpus = [filter_stopwords(list(jieba.cut(chunk["text"]))) for chunk in chunks]
    
    # 第二步：用分词结果建立BM25索引
    bm25 = BM25Okapi(tokenized_corpus)
    
    return bm25


def bm25_search(query, chunks, bm25_index, top_k=3):
    """
    用BM25算法检索，返回最相关的 top_k 个块
    """
    # 把问题也分词
    tokenized_query = filter_stopwords(list(jieba.cut(query)))
    
    # 计算这个问题和每个块的BM25匹配分数
    scores = bm25_index.get_scores(tokenized_query)
    
    # 把分数和对应的块绑在一起，按分数从高到低排序
    scored_chunks = list(zip(chunks, scores))
    scored_chunks.sort(key=lambda x: x[1], reverse=True)
    
    # 取前 top_k 个
    results = []
    for chunk, score in scored_chunks[:top_k]:
        results.append({
            "chunk_id": chunk["chunk_id"],
            "text": chunk["text"],
            "page": chunk["page"],
            "bm25_score": score
        })
    
    return results


if __name__ == "__main__":
    raw_docs_dir = "data/raw_docs"
    pdf_files = [f for f in os.listdir(raw_docs_dir) if f.endswith(".pdf")]
    test_file = os.path.join(raw_docs_dir, pdf_files[0])
    
    pages = parse_pdf(test_file)
    chunks = split_documents(pages)
    
    bm25_index = build_bm25_index(chunks)
    
    test_query = "DUOS-PointNet++模型结构"
    print(f"问题: {test_query}\n")
    print("BM25检索结果：\n")
    
    results = bm25_search(test_query, chunks, bm25_index)
    for i, r in enumerate(results):
        print(f"【第{i+1}名】来自第{r['page']}页，BM25分数={r['bm25_score']:.4f}")
        print(r["text"][:200])
        print("-" * 60)