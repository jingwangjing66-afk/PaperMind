from zhipuai import ZhipuAI
from dotenv import load_dotenv
import chromadb
import os
from pdf_parser import parse_pdf
from text_splitter import split_documents

load_dotenv()
api_key = os.getenv("ZHIPU_API_KEY")
client = ZhipuAI(api_key=api_key)


def get_embedding(text):
    """
    调用智谱AI的向量化接口，把一段文字变成向量
    """
    response = client.embeddings.create(
        model="embedding-3",
        input=text
    )
    return response.data[0].embedding


def build_vector_db(chunks, db_path="chroma_db", collection_name="paper_collection"):
    """
    把所有文本块转换成向量，存入 ChromaDB
    """
    # 创建一个本地持久化的数据库客户端
    # persistent 的意思是：数据存在硬盘上，关掉程序再打开还在，不会丢
    chroma_client = chromadb.PersistentClient(path=db_path)
    
    # 如果之前已经建过同名collection，先删掉重建，避免数据重复
    try:
        chroma_client.delete_collection(collection_name)
    except Exception:
        pass
    
    collection = chroma_client.create_collection(collection_name)
    
    print(f"开始向量化 {len(chunks)} 个文本块...")
    
    for i, chunk in enumerate(chunks):
        embedding = get_embedding(chunk["text"])
        
        collection.add(
            ids=[chunk["chunk_id"]],
            embeddings=[embedding],
            documents=[chunk["text"]],
            metadatas=[{"page": chunk["page"]}]
        )
        
        if (i + 1) % 10 == 0:
            print(f"已处理 {i + 1}/{len(chunks)}")
    
    print("向量化完成，已存入 ChromaDB")
    return collection


if __name__ == "__main__":
    raw_docs_dir = "data/raw_docs"
    pdf_files = [f for f in os.listdir(raw_docs_dir) if f.endswith(".pdf")]
    test_file = os.path.join(raw_docs_dir, pdf_files[0])
    
    pages = parse_pdf(test_file)
    chunks = split_documents(pages)
    
    build_vector_db(chunks)