import os
from typing import Dict, Any, List
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from .ai_interface import AIInterface
from .google_embedding import GoogleEmbeddingProvider
import json

class GeminiProvider(AIInterface):
    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash", temperature: float = 0.7):
        os.environ["GOOGLE_API_KEY"] = api_key
        self.llm = ChatGoogleGenerativeAI(
            model=model_name,
            temperature=temperature,
            max_tokens=None,
            timeout=None,
            max_retries=2
        )
        self.embedding_provider = GoogleEmbeddingProvider(api_key, "models/embedding-001")
        
    def generate_response_with_prompt(self, system_prompt: str, user_message: str, context: str = None, conversation_history: str = None) -> str:
        """Generate response using system prompt, context, conversation history, and user message"""
        if conversation_history:
            prompt_template = ChatPromptTemplate.from_messages([
                ("system", "{system_prompt}\n\nContext: {context}\n\nConversation History:\n{conversation_history}"),
                ("human", "{user_message}")
            ])
            
            chain = prompt_template | self.llm
            response = chain.invoke({
                "system_prompt": system_prompt,
                "context": context or "No additional context provided",
                "conversation_history": conversation_history,
                "user_message": user_message
            })
        else:
            prompt_template = ChatPromptTemplate.from_messages([
                ("system", "{system_prompt}\n\nContext: {context}"),
                ("human", "{user_message}")
            ])
            
            chain = prompt_template | self.llm
            response = chain.invoke({
                "system_prompt": system_prompt,
                "context": context or "No additional context provided",
                "user_message": user_message
            })
        return response.content
        
    async def generate_response(self, message: str, context: str = None) -> str:
        """Legacy method for backward compatibility"""
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful customer service assistant. Context: {context}"),
            ("human", "{message}"),
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({
            "context": context or "No additional context provided",
            "message": message
        })
        return response.content
    
    async def extract_user_info(self, conversation_history: List[Dict]) -> Dict[str, Any]:
        conversation_text = "\n".join([f"{msg['sender']}: {msg['content']}" for msg in conversation_history])
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", "From the following conversation, extract any user information like name, email, phone, or other relevant details. Return the information in JSON format."),
            ("human", "Conversation:\n{conversation}\n\nExtract information as JSON (return empty dict if no information found):"),
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({"conversation": conversation_text})
        
        try:
            return json.loads(response.content)
        except json.JSONDecodeError:
            return {}
    
    async def generate_embeddings(self, text: str) -> List[float]:
        return self.embedding_provider.generate_embeddings(text)
