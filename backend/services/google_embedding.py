import os
from typing import List
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from .embedding_interface import EmbeddingInterface

class GoogleEmbeddingProvider(EmbeddingInterface):
    def __init__(self, api_key: str, model_name: str = "models/embedding-001"):
        os.environ["GOOGLE_API_KEY"] = api_key
        self.embeddings = GoogleGenerativeAIEmbeddings(model=model_name)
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
        # Standard dimensions for Google embedding models
        model_dimensions = {
            "models/embedding-001": 768,
            "models/text-embedding-004": 768,
            "models/gemini-embedding-exp-03-07": 3072
        }
        return model_dimensions.get(self.model_name, 768)  # Default to 768 if unknown 