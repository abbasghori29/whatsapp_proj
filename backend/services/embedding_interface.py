from abc import ABC, abstractmethod
from typing import List

class EmbeddingInterface(ABC):
    """Common interface for embedding providers"""
    
    @abstractmethod
    def __init__(self, api_key: str, model_name: str = None):
        pass
    
    @abstractmethod
    def generate_embeddings(self, text: str) -> List[float]:
        """Generate embeddings for a single text"""
        pass
    
    @abstractmethod
    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        pass
    
    @abstractmethod
    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by this model"""
        pass 