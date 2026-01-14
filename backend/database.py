import datetime
import uuid
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text, ForeignKey, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session

# --- Configuration ---
DATABASE_URL = "sqlite:///./chat_history.db"

Base = declarative_base()

# --- Models ---
class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    title = Column(String, default="New Conversation")
    
    # Relationship to messages
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String, ForeignKey("conversations.id"))
    role = Column(String)  # 'user', 'assistant'
    content = Column(Text)
    has_citation = Column(Boolean, default=False)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

    conversation = relationship("Conversation", back_populates="messages")

# --- Engine & Session ---
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Initializes the database tables."""
    Base.metadata.create_all(bind=engine)

# --- CRUD Operations ---
def create_new_conversation(db: Session, title: str = None) -> str:
    """Creates a new conversation thread."""
    if not title:
        title = f"Chat {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
    
    new_chat = Conversation(title=title)
    db.add(new_chat)
    db.commit()
    db.refresh(new_chat)
    return new_chat.id

def add_message_to_db(db: Session, conversation_id: str, role: str, content: str, has_citation: bool = False):
    """Adds a message to the history."""
    msg = Message(
        conversation_id=conversation_id, 
        role=role, 
        content=content,
        has_citation=has_citation
    )
    db.add(msg)
    db.commit()

def get_chat_history(db: Session, conversation_id: str):
    """Retrieves all messages for a specific conversation."""
    return db.query(Message).filter(Message.conversation_id == conversation_id).order_by(Message.id).all()

def get_all_conversations(db: Session):
    """Retrieves all conversations, newest first."""
    return db.query(Conversation).order_by(Conversation.created_at.desc()).all()

def delete_conversation(db: Session, conversation_id: str):
    """Deletes a conversation and all its messages."""
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if conv:
        db.delete(conv)
        db.commit()

def update_conversation_title(db: Session, conversation_id: str, new_title: str):
    """Updates the title of a conversation."""
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if conv:
        conv.title = new_title
        db.commit()
