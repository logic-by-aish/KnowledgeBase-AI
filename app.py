import streamlit as st
import os
import uuid
from dotenv import load_dotenv

from backend.database import init_db, SessionLocal, create_new_conversation, add_message_to_db, get_chat_history, get_all_conversations, delete_conversation, update_conversation_title
from backend.rag_manager import RAGManager
from backend.llm_engine import LLMEngine

# --- 1. Setup & Configuration ---
load_dotenv()
st.set_page_config(page_title="AI Assistant", page_icon="🤖", layout="wide")

# Hide Streamlit elements (Deploy button, Menu, etc.)
st.markdown("""
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .stAppDeployButton {display:none;}
    header {visibility: hidden;}
    </style>
""", unsafe_allow_html=True)

if "GOOGLE_API_KEY" not in os.environ:
    st.error("GOOGLE_API_KEY not found. Please set it in your .env file.")
    st.stop()

# Initialize DB
init_db()

# --- 2. Session State Initialization ---
if "conversation_id" not in st.session_state:
    db = SessionLocal()
    st.session_state.conversation_id = create_new_conversation(db)
    db.close()

if "messages" not in st.session_state:
    st.session_state.messages = []

if "rag_manager" not in st.session_state:
    st.session_state.rag_manager = RAGManager(os.environ["GOOGLE_API_KEY"])

if "llm_engine" not in st.session_state:
    st.session_state.llm_engine = LLMEngine(os.environ["GOOGLE_API_KEY"])

if "docs_ingested" not in st.session_state:
    st.session_state.docs_ingested = False

# --- 3. Sidebar: File Upload & Controls ---
with st.sidebar:
    st.title("Settings")
    st.markdown("---")
    
    st.subheader("📚 Knowledge Base")
    uploaded_files = st.file_uploader(
        "Upload PDF, DOCX, TXT, MD (Max 10MB)", 
        type=["pdf", "txt", "docx", "md"], 
        accept_multiple_files=True
    )
    
    if uploaded_files:
        if st.button("Process Documents"):
            with st.status("Ingesting documents...", expanded=True) as status:
                total_chunks = 0
                for uploaded_file in uploaded_files:
                    # Check size (10MB limit)
                    if uploaded_file.size > 10 * 1024 * 1024:
                        st.error(f"Skipped {uploaded_file.name}: Too large (>10MB)")
                        continue
                        
                    st.write(f"Processing {uploaded_file.name}...")
                    try:
                        chunks = st.session_state.rag_manager.ingest_file(uploaded_file, uploaded_file.name)
                        total_chunks += chunks
                    except Exception as e:
                        st.error(f"Error processing {uploaded_file.name}: {e}")
                
                if total_chunks > 0:
                    st.session_state.docs_ingested = True
                    status.update(label="Ingestion Complete!", state="complete", expanded=False)
                    st.success(f"Added {total_chunks} chunks to knowledge base.")
                else:
                    st.warning("No text extracted from files.")

    st.markdown("---")
    force_search = st.toggle("🌐 Force Web Search", help="Override AI to search Google.")

    if st.button("New Conversation"):
        db = SessionLocal()
        st.session_state.conversation_id = create_new_conversation(db)
        db.close()
        st.session_state.messages = []
        st.rerun()

    st.markdown("---")
    st.subheader("🕒 History")
    
    # Load past conversations
    db = SessionLocal()
    history = get_all_conversations(db)
    db.close()
    
    # Create a mapping of display_name -> conversation_id
    history_options = {f"{c.title} ({c.created_at.strftime('%m/%d %H:%M')})": c.id for c in history}
    
    # If we have history, show selection
    if history_options:
        selected_label = st.selectbox(
            "Select previous chat:",
            options=list(history_options.keys()),
            index=None,
            placeholder="Choose a conversation..."
        )
        
        if selected_label:
            selected_id = history_options[selected_label]
            if selected_id != st.session_state.conversation_id:
                st.session_state.conversation_id = selected_id
                st.session_state.messages = []
                
                # Load messages from DB
                db = SessionLocal()
                db_msgs = get_chat_history(db, selected_id)
                db.close()
                
                for msg in db_msgs:
                    st.session_state.messages.append({
                        "role": msg.role,
                        "content": msg.content,
                        "timestamp": msg.timestamp.strftime("%H:%M") if msg.timestamp else ""
                    })
                st.rerun()

        st.markdown("---")
        if st.button("🗑️ Delete Current Chat", use_container_width=True):
            db = SessionLocal()
            delete_conversation(db, st.session_state.conversation_id)
            # Create a new conversation immediately so we don't have a null ID
            st.session_state.conversation_id = create_new_conversation(db)
            db.close()
            st.session_state.messages = []
            st.rerun()


import datetime

# --- 4. Main Chat Interface ---
st.title("🤖 AI Assistant")
st.caption("Powered by Gemini 2.0 • RAG • Web Search")

# Load history from DB on first load (optional, but good for persistence)
# For this session state approach, we just keep memory in session_state for speed, 
# but we write to DB for audit.
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if "timestamp" in message:
            st.caption(f"_{message['timestamp']}_")

# --- 5. Chat Logic ---
if prompt := st.chat_input("Ask me anything..."):
    # 1. User Message
    timestamp = datetime.datetime.now().strftime("%H:%M")
    st.session_state.messages.append({"role": "user", "content": prompt, "timestamp": timestamp})
    with st.chat_message("user"):
        st.markdown(prompt)
        st.caption(f"_{timestamp}_")
    
    # Save to DB
    db = SessionLocal()
    add_message_to_db(db, st.session_state.conversation_id, "user", prompt)
    
    # --- AUTO-TITLE GENERATION ---
    # If this is the first message (or title is generic), generate a title
    if len(st.session_state.messages) == 1:
        try:
            # Quick summary using the LLM
            summary_prompt = f"Summarize this user query into a short title (max 5 words): {prompt}"
            new_title = st.session_state.llm_engine.simple_chat(summary_prompt).strip().replace('"', '')
            update_conversation_title(db, st.session_state.conversation_id, new_title)
        except:
            pass # Fallback to default title
            
    db.close()



    # 2. Assistant Response
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        full_response = ""
        
        # --- A. Intent Determination ---
        # If docs are ingested, we lean towards RAG if the query looks relevant.
        # Otherwise we check for Search.
        intent = st.session_state.llm_engine.determine_intent(prompt)
        
        # User Override
        if force_search:
            intent = "search"
        
        # Override intent if docs exist and query is ambiguous -> default to trying RAG first?
        # A simple hybrid approach: If docs exist, always try retrieval. 
        # If retrieval is empty, fall back to Search or Chat.
        
        context_text = ""
        use_search = False
        
        status_text = "Thinking..."
        
        if st.session_state.docs_ingested:
            status_text = "Searching knowledge base..."
            # Try RAG
            context_text = st.session_state.rag_manager.query_context(prompt)
            if context_text:
                intent = "rag" # We found something!
            else:
                # If we intended RAG but found nothing, maybe switch to search?
                if intent == "rag":
                    status_text = "Not found in docs. Searching web..."
                    intent = "search"

        if intent == "search":
            use_search = True
            status_text = "Searching the web for latest info..."

        # --- B. Generation ---
        stream = None
        error_msg = None

        with st.status(status_text, expanded=False) as status:
            if context_text:
                st.write("Found relevant document context.")
            if use_search:
                st.write("Connecting to Google Search...")
            
            # Prepare history object for Gemini
            # (We only send the last few turns to save context window/tokens)
            recent_history = [
                type('obj', (object,), {'role': m['role'], 'content': m['content']}) 
                for m in st.session_state.messages[-5:] # last 5 messages
            ]
            
            status.update(label="Acquiring info...", state="running")
            
            # Stream init
            try:
                stream = st.session_state.llm_engine.generate_stream(
                    query=prompt,
                    history=recent_history,
                    context=context_text,
                    use_search=use_search
                )
                status.update(label="Complete", state="complete")
                
            except Exception as e:
                status.update(label="Error", state="error")
                error_msg = str(e)
                st.error(f"An error occurred: {e}")

        # --- C. Display Response (Outside Status) ---
        if stream:
            full_response = st.write_stream(stream)
        elif error_msg:
            full_response = "I encountered an error processing your request."

    # 3. Save Assistant Response
    timestamp = datetime.datetime.now().strftime("%H:%M")
    st.session_state.messages.append({"role": "assistant", "content": full_response, "timestamp": timestamp})
    st.caption(f"_{timestamp}_") # Show timestamp for the just-generated message
    
    db = SessionLocal()
    add_message_to_db(db, st.session_state.conversation_id, "assistant", full_response)
    db.close()

