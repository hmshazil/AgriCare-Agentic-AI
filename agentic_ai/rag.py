import os
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.chat_models import init_chat_model

KB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base", "agricare_guidelines.md")
INDEX_DIR = os.path.join(os.path.dirname(__file__), "faiss_index")

def get_vectorstore():
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    if os.path.exists(INDEX_DIR):
        return FAISS.load_local(INDEX_DIR, embeddings, allow_dangerous_deserialization=True)
    loader = TextLoader(KB_PATH, encoding="utf-8")
    docs = loader.load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=400, chunk_overlap=50)
    chunks = splitter.split_documents(docs)
    vectorstore = FAISS.from_documents(chunks, embeddings)
    vectorstore.save_local(INDEX_DIR)
    return vectorstore

def corrective_rag_search(query: str) -> dict:
    """Retrieve documents and grade relevance (CRAG) to prevent hallucinated advice."""
    vs = get_vectorstore()
    docs = vs.as_retriever(search_kwargs={"k": 3}).invoke(query)
    if not docs:
        return {"status": "no_docs", "relevant_context": "", "fallback_needed": True}

    grader = init_chat_model("openai/gpt-oss-20b", model_provider="groq", temperature=0)
    relevant_chunks = []
    for d in docs:
        grade_prompt = (
            f"Is the following agricultural document relevant to answering the query? "
            f"Reply ONLY 'YES' or 'NO'.\nQuery: {query}\nDocument: {d.page_content}"
        )
        verdict = grader.invoke(grade_prompt).content.strip().upper()
        if "YES" in verdict:
            relevant_chunks.append(d.page_content)

    if not relevant_chunks:
        return {
            "status": "low_relevance_filtered",
            "relevant_context": "",
            "fallback_needed": True,
            "note": "Retrieved chunks failed CRAG relevance grading; fallback to MySQL disease catalog."
        }

    return {
        "status": "verified_relevant",
        "relevant_context": "\n---\n".join(relevant_chunks),
        "fallback_needed": False
    }