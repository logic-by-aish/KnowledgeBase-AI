# AI Assistant (RAG + Web Search)

A production-ready conversational AI assistant built with **Streamlit** and **Google Gemini 2.0**. This application features a dual-engine architecture that intelligently switches between **RAG (Retrieval Augmented Generation)** for user uploaded documents and **Real-Time Web Search** for current events.

## 🚀 Features

*   **Intelligent Routing**: Automatically detects if a user is asking about an uploaded document or a general web query.
*   **RAG Pipeline**: Upload PDF, DOCX, TXT, or MD files. The system chunks, embeds, and retrieves relevant context using **ChromaDB** and **Gemini Embeddings**.
*   **Real-Time Web Search**: Integrates **DuckDuckGo Search** to provide up-to-date answers with citations.
*   **Persistent Memory**: All conversations are stored in a local **SQLite** database, allowing you to switch between past threads.
*   **Streaming UI**: Real-time token streaming for a responsive chat experience.
*   **Clean Interface**: Minimalist UI with sidebar history, file management, and specific controls.

---

## 📂 Project Structure

```text
fyora/
├── app.py                 # Main Streamlit Application (UI & Orchestration)
├── requirements.txt       # Python Dependencies
├── .env.example           # Environment Variables Template
├── backend/
│   ├── database.py        # SQLite Database Layer (SQLAlchemy)
│   ├── rag_manager.py     # RAG Logic (Ingestion, Chunking, ChromaDB)
│   └── llm_engine.py      # LLM Logic (Gemini 2.0, Intent Detection, Search)
└── chroma_db/             # Vector Database Storage (Created on runtime)
```

---

## 🛠️ Setup & Installation

### Prerequisites
*   Python 3.10+
*   A Google Cloud API Key (for Gemini)

### 1. Clone & Configure
```bash
# Clone the repository (if applicable) or navigate to folder
cd fyora

# Create a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Variables
Create a file named `.env` in the root directory and add your API key:
```ini
GOOGLE_API_KEY=your_actual_api_key_here
```

### 3. Run the Application
```bash
streamlit run app.py
```
The application will open in your browser at `http://localhost:8501`.

---

## 💾 Database Overview

### Relational DB (SQLite)
Stores conversation history and metadata.
*   **File**: `chat_history.db`
*   **Table `conversations`**: `id` (UUID), `title`, `created_at`.
*   **Table `messages`**: `id`, `conversation_id`, `role` (user/assistant), `content`, `timestamp`.

### Vector DB (ChromaDB)
Stores embeddings of uploaded documents for RAG.
*   **File**: `chroma_db/` (Directory)
*   **Collection**: `ai_knowledge_base`
*   **Embedding Model**: `models/text-embedding-004`

---

## 💡 Usage Guide

1.  **Chatting**: Just type in the input box. The AI remembers context within the current thread.
2.  **Web Search**: 
    *   Ask "What is the stock price of Google?" -> AI auto-detects search intent.
    *   **Force Search**: Toggle "Force Web Search" in the sidebar to override the AI.
3.  **Document Q&A (RAG)**:
    *   Upload a PDF/DOCX in the sidebar.
    *   Click "Process Documents".
    *   Ask questions like "Summarize the uploaded report".
4.  **History**: Use the sidebar dropdown to switch between past conversations.
5.  **Delete**: Click "Delete Current Chat" to remove the active thread from the database.
