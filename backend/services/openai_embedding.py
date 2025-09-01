import os
from typing import List
from langchain_openai import OpenAIEmbeddings
from .embedding_interface import EmbeddingInterface

class OpenAIEmbeddingProvider(EmbeddingInterface):
    def __init__(self, api_key: str, model_name: str = "text-embedding-3-large"):
        os.environ["OPENAI_API_KEY"] = api_key
        self.embeddings = OpenAIEmbeddings(model=model_name)
        self.model_name = model_name
        self.api_key = api_key
        
    def generate_embeddings(self, text: str) -> List[float]:
        """Generate embeddings for a single text"""
        return self.embeddings.embed_query(text)
    
    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        return self.embeddings.embed_documents(texts)
    
    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by this model"""
        # Standard dimensions for OpenAI embedding models
        model_dimensions = {
            "text-embedding-3-large": 3072,
            "text-embedding-3-small": 3072,
            "text-embedding-ada-002": 3072
        }
        return model_dimensions.get(self.model_name, 3072)  # Default to 1536 if unknown 