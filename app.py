import streamlit as st
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), "src"))

from chat_engine import ChatEngine

# 页面基础配置
st.set_page_config(
    page_title="PaperMind - 论文智能问答助手",
    page_icon="📄",
    layout="wide"
)

st.title("📄 PaperMind - 论文智能问答助手")
st.caption("基于混合检索（向量+BM25）+ 智能路由 + 多轮记忆 + 结构化溯源的RAG问答系统")

# ---------- 侧边栏：上传PDF ----------
with st.sidebar:
    st.header("📁 文档管理")
    uploaded_file = st.file_uploader("上传一篇论文PDF", type=["pdf"])

    if uploaded_file is not None:
        # 把上传的文件保存到 data/raw_docs 文件夹
        save_path = os.path.join("data", "raw_docs", uploaded_file.name)
        with open(save_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

        # 只有当换了一篇新文档，或者还没初始化过，才重新构建知识库
        # （避免每次刷新页面都重新跑一遍向量化，浪费时间和API额度）
        if "current_pdf" not in st.session_state or st.session_state.current_pdf != uploaded_file.name:
            with st.spinner("正在解析文档、构建知识库，请稍候..."):
                st.session_state.engine = ChatEngine(save_path)
                st.session_state.current_pdf = uploaded_file.name
                st.session_state.messages = []  # 换文档后清空对话历史

        st.success(f"当前知识库：{uploaded_file.name}")
    else:
        st.info("请上传一篇PDF论文，开始智能问答")

    st.divider()
    st.caption("技术栈：LangChain · ChromaDB · BM25 · GLM-4 · RRF混合检索")

# ---------- 主区域：对话界面 ----------

# 初始化对话历史（Streamlit的机制：用session_state保存网页刷新后依然存在的数据）
if "messages" not in st.session_state:
    st.session_state.messages = []

# 把之前的对话历史都显示出来
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 底部的输入框
user_input = st.chat_input("请输入你的问题...")

if user_input:
    if "engine" not in st.session_state:
        st.warning("请先在左侧上传一篇PDF文档")
    else:
        # 把用户的提问显示出来，并记录到历史
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        # 调用我们的对话引擎，获取回答
        with st.chat_message("assistant"):
            with st.spinner("正在检索与生成回答..."):
                answer = st.session_state.engine.chat(user_input)
            st.markdown(answer)

        st.session_state.messages.append({"role": "assistant", "content": answer})