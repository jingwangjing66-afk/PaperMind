from langchain_text_splitters import RecursiveCharacterTextSplitter
from pdf_parser import parse_pdf
import os


def split_documents(pages_content, chunk_size=500, chunk_overlap=50):
    """
    把PDF每一页的内容切成小块
    chunk_size: 每块大概多少字
    chunk_overlap: 相邻两块之间重叠多少字，防止切断关键信息
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "，", " ", ""]
        # 优先按段落切，其次按句号，最后没办法才硬切
    )
    
    all_chunks = []
    for page_data in pages_content:
        page_num = page_data["page"]
        text = page_data["text"]
        
        # 把这一页的文字切成若干小块
        chunks = splitter.split_text(text)
        
        for i, chunk_text in enumerate(chunks):
            all_chunks.append({
                "chunk_id": f"page{page_num}_chunk{i}",
                "page": page_num,
                "text": chunk_text
            })
    
    return all_chunks


if __name__ == "__main__":
    raw_docs_dir = "data/raw_docs"
    pdf_files = [f for f in os.listdir(raw_docs_dir) if f.endswith(".pdf")]
    test_file = os.path.join(raw_docs_dir, pdf_files[0])
    
    pages = parse_pdf(test_file)
    chunks = split_documents(pages)
    
    print(f"总共切出 {len(chunks)} 个文本块\n")
    print("前3个块的内容预览：\n")
    for chunk in chunks[:3]:
        print(f"[{chunk['chunk_id']}] (第{chunk['page']}页)")
        print(chunk['text'][:150])
        print("-" * 50)