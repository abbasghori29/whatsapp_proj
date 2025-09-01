from abc import ABC, abstractmethod
from typing import Dict, Any, List

class AIInterface(ABC):
    """Common interface for AI providers"""
    
    @abstractmethod
    def __init__(self, api_key: str, model_name: str = None):
        pass
    
    @abstractmethod
    async def generate_response(self, message: str, context: str = None) -> str:
        """Generate a response to a message"""
        pass
    
    @abstractmethod
    async def extract_user_info(self, conversation_history: List[Dict]) -> Dict[str, Any]:
        """Extract user information from conversation history"""
        pass
    
    @abstractmethod
    async def generate_embeddings(self, text: str) -> List[float]:
        """Generate embeddings for text"""
        pass
