from zhipuai import ZhipuAI
from dotenv import load_dotenv
import chromadb
import os
from vector_store import get_embedding

load_dotenv()
api_key = os.getenv("ZHIPU_API_KEY")
client = ZhipuAI(api_key=api_key)


def vector_search(query, db_path="chroma_db", collection_name="paper_collection", top_k=3):
    """
    向量检索：把问题也变成向量，去数据库里找最相似的 top_k 个文本块
    """
    chroma_client = chromadb.PersistentClient(path=db_path)
    collection = chroma_client.get_collection(collection_name)
    
    # 第一步：把用户的问题也转换成向量
    query_embedding = get_embedding(query)
    
    # 第二步：在数据库里找向量最接近的几个块
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k
    )
    
    # 整理一下返回格式，方便后面用
    retrieved_chunks = []
    for i in range(len(results["ids"][0])):
        retrieved_chunks.append({
            "chunk_id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "page": results["metadatas"][0][i]["page"],
            "distance": results["distances"][0][i]  # 距离越小，越相似
        })
    
    return retrieved_chunks


if __name__ == "__main__":
    # 测试：拿一个和论文相关的问题来检索
    test_query = "这篇论文用了什么方法来测量牛的体型？"
    
    print(f"问题: {test_query}\n")
    print("检索结果（最相关的3个文本块）：\n")
    
    results = vector_search(test_query)
    
    for i, chunk in enumerate(results):
        print(f"【第{i+1}名】来自第{chunk['page']}页，相似度距离={chunk['distance']:.4f}")
        print(chunk["text"][:200])
        print("-" * 60)