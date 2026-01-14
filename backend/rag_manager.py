import os
import chromadb
from chromadb.utils import embedding_functions
import google.generativeai as genai
from langchain_text_splitters import RecursiveCharacterTextSplitter
import pypdf
import docx
import io

# --- Configuration ---
CHROMA_PATH = "./chroma_db"
EMBEDDING_MODEL = "models/text-embedding-004"

class GeminiEmbeddingFunction(chromadb.EmbeddingFunction):
    """Wrapper for Gemini Embeddings to work with ChromaDB."""
    def __init__(self, api_key):
        self.api_key = api_key
        genai.configure(api_key=self.api_key)

    def __call__(self, input: list[str]) -> list[list[float]]:
        if not input:
            return []
        
        embeddings = []
        for text in input:
            result = genai.embed_content(
                model=EMBEDDING_MODEL,
                content=text,
                task_type="retrieval_document"
            )
            embeddings.append(result['embedding'])
        return embeddings

class RAGManager:
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("API Key is required for RAG Manager")
        
        self.embedding_fn = GeminiEmbeddingFunction(api_key)
        self.client = chromadb.PersistentClient(path=CHROMA_PATH)
        
        self.collection = self.client.get_or_create_collection(
            name="ai_knowledge_base",
            embedding_function=self.embedding_fn
        )
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )

    def ingest_file(self, file_obj, filename: str) -> int:
        """
        Reads a file (PDF/TXT/DOCX/MD), chunks it, and adds to ChromaDB.
        Returns the number of chunks added.
        """
        text = ""
        lower_name = filename.lower()
        
        try:
            if lower_name.endswith('.pdf'):
                pdf_reader = pypdf.PdfReader(file_obj)
                for page in pdf_reader.pages:
                    extracted = page.extract_text()
                    if extracted:
                        text += extracted + "\n"
            elif lower_name.endswith('.docx'):
                doc = docx.Document(file_obj)
                text = "\n".join([para.text for para in doc.paragraphs])
            else:
                # MD, TXT
                text = file_obj.read().decode("utf-8")
        except Exception as e:
            print(f"Error reading file {filename}: {e}")
            return 0
            
        if not text.strip():
            return 0

        chunks = self.text_splitter.split_text(text)
        
        if not chunks:
            return 0

        ids = [f"{filename}_{i}" for i in range(len(chunks))]
        metadatas = [{"source": filename, "chunk_index": i} for i in range(len(chunks))]
        
        self.collection.add(
            documents=chunks,
            ids=ids,
            metadatas=metadatas
        )
        
        return len(chunks)

    def query_context(self, query: str, n_results: int = 3) -> str:
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        if not results['documents'] or not results['documents'][0]:
            return ""
            
        context_parts = []
        for i, doc in enumerate(results['documents'][0]):
            meta = results['metadatas'][0][i]
            source = meta.get('source', 'Unknown')
            context_parts.append(f"[Source: {source}]\n{doc}")
            
        return "\n\n".join(context_parts)

    def clear_database(self):
        self.client.delete_collection("ai_knowledge_base")
        self.collection = self.client.get_or_create_collection(
            name="ai_knowledge_base",
            embedding_function=self.embedding_fn
        )