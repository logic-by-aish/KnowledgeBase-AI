import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
from duckduckgo_search import DDGS

# --- Configuration ---
MODEL_NAME = "gemini-2.0-flash" 
SYSTEM_INSTRUCTION = """
You are a helpful AI Assistant. 
Your goal is to provide accurate, helpful, and professional answers.
You have access to context from uploaded documents and real-time web search results.

RULES:
1. If the user asks about content from an uploaded document (context provided), PRIORITIZE that information.
2. If real-time web search results are provided, use them to answer queries about current events or facts.
3. If the user just wants to chat, be friendly and professional.
4. Always cite your sources (document name or website URL) when using external info.
"""

class LLMEngine:
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("API Key is required for LLM Engine")
        
        genai.configure(api_key=api_key)
        
        # Main Model (No complex tools to avoid API version conflicts)
        self.model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            system_instruction=SYSTEM_INSTRUCTION
        )

    def determine_intent(self, query: str) -> str:
        """Simple heuristic to decide intent."""
        q_lower = query.lower()
        search_triggers = ["current", "latest", "news", "today", "weather", "price", "who is", "what is"]
        if any(trigger in q_lower for trigger in search_triggers):
            return "search"
        return "chat"

    def perform_web_search(self, query: str, max_results: int = 5) -> str:
        """Executes a DuckDuckGo search and returns a formatted context string."""
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
                if not results:
                    return ""
                
                search_context = "REAL-TIME WEB SEARCH RESULTS:\n"
                for r in results:
                    search_context += f"- Title: {r['title']}\n  URL: {r['href']}\n  Snippet: {r['body']}\n\n"
                return search_context
        except Exception as e:
            print(f"Search Error: {e}")
            return ""

    def generate_stream(self, query: str, history: list, context: str = "", use_search: bool = False):
        """Generates a streaming response with injected context."""
        
        # 1. Fetch Web Context if needed
        web_context = ""
        if use_search:
            web_context = self.perform_web_search(query)

        # 2. Combine Contexts
        combined_context = ""
        if context:
            combined_context += f"DOCUMENT CONTEXT:\n{context}\n\n"
        if web_context:
            combined_context += f"{web_context}\n\n"

        # 3. Build Prompt
        final_prompt = query
        if combined_context:
            final_prompt = f"{combined_context}USER QUERY: {query}"

        # 4. Prepare History
        gemini_history = []
        for msg in history:
            role = "user" if msg.role == "user" else "model"
            gemini_history.append({"role": role, "parts": [msg.content]})

        # 5. Start Chat & Stream
        chat = self.model.start_chat(history=gemini_history)
        response = chat.send_message(final_prompt, stream=True)
        
        for chunk in response:
            if chunk.text:
                yield chunk.text

    def simple_chat(self, query: str):
        """Helper for quick checks."""
        response = self.model.generate_content(query)
        return response.text