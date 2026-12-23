import fitz  # PyMuPDF库的导入名字叫fitz，这是历史原因
import os

def parse_pdf(file_path):
    """
    解析PDF文件，返回每一页的文本内容
    返回格式：[{"page": 页码, "text": 内容}, ...]
    """
    doc = fitz.open(file_path)
    pages_content = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        pages_content.append({
            "page": page_num + 1,  # 页码从1开始，更符合人的阅读习惯
            "text": text
        })
    
    doc.close()
    return pages_content


if __name__ == "__main__":
    # 测试用：解析 raw_docs 文件夹里的第一个PDF
    raw_docs_dir = "data/raw_docs"
    pdf_files = [f for f in os.listdir(raw_docs_dir) if f.endswith(".pdf")]
    
    if not pdf_files:
        print("错误：data/raw_docs 文件夹里没有找到PDF文件，请先放一个进去")
    else:
        test_file = os.path.join(raw_docs_dir, pdf_files[0])
        print(f"正在解析: {test_file}")
        
        result = parse_pdf(test_file)
        
        print(f"\n总页数: {len(result)}")
        print(f"\n第1页内容预览（前300字）:")
        print(result[0]["text"][:300])