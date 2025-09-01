import os
from pinecone import Pinecone, ServerlessSpec
from langchain_pinecone import PineconeVectorStore
from langchain_core.documents import Document
from typing import List, Dict, Any, Optional
from uuid import uuid4
from config.settings import settings
from sqlalchemy.orm import Session
from services.google_embedding import GoogleEmbeddingProvider
from services.openai_embedding import OpenAIEmbeddingProvider
from services.vector_db_config_service import VectorDBConfigService

class VectorDBService:
    def __init__(self, db_session: Session = None, tenant_id: int = None):
        self.db_session = db_session
        self.tenant_id = tenant_id
        
        # Initialize Pinecone with tenant-specific API key if available
        if tenant_id and db_session:
            self.vector_db_config_service = VectorDBConfigService(db_session)
            tenant_api_key = self.vector_db_config_service.get_tenant_pinecone_api_key(tenant_id)
            if tenant_api_key:
                self.pc = Pinecone(api_key=tenant_api_key)
            else:
                # Fallback to global API key if tenant doesn't have one configured
                self.pc = Pinecone(api_key=settings.pinecone_api_key)
        else:
            # Use global API key for backward compatibility
            self.pc = Pinecone(api_key=settings.pinecone_api_key)
        
    def _get_provider_dimension(self, provider_name: str, model_name: str) -> int:
        """Get the dimension size for a specific provider and model"""
        if provider_name == "OpenAI":
            return OpenAIEmbeddingProvider("dummy", model_name).get_embedding_dimension()
        elif provider_name == "Google":
            return GoogleEmbeddingProvider("dummy", model_name).get_embedding_dimension()
        else:
            raise ValueError(f"Unsupported provider: {provider_name}")
        
    def _get_tenant_provider_index_name(self, tenant_id: int, provider_name: str, tenant_name: str = None) -> str:
        """Generate tenant and provider specific index name"""
        if tenant_name:
            # Sanitize tenant name for Pinecone index naming requirements
            import re
            sanitized_name = re.sub(r'[^a-z0-9-]', '', tenant_name.lower().replace(' ', '-'))
            index_name = f"{sanitized_name}-{tenant_id}-{provider_name.lower()}-pinecone"
        else:
            # Fallback if tenant name not provided
            index_name = f"tenant-{tenant_id}-{provider_name.lower()}-pinecone"
        
        # Ensure index name meets Pinecone requirements
        if len(index_name) > 45:
            index_name = f"t{tenant_id}-{provider_name.lower()}-pinecone"[:45]
            
        return index_name
    
    def _ensure_tenant_provider_index_exists(self, tenant_id: int, provider_name: str, model_name: str, tenant_name: str = None):
        """Create tenant and provider specific index if it doesn't exist"""
        index_name = self._get_tenant_provider_index_name(tenant_id, provider_name, tenant_name)
        
        if not self.pc.has_index(index_name):
            dimension = self._get_provider_dimension(provider_name, model_name)
            self.pc.create_index(
                name=index_name,
                dimension=dimension,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1"),
            )
        
        return self.pc.Index(index_name)
    
    def get_tenant_provider_index(self, tenant_id: int, provider_name: str, model_name: str, tenant_name: str = None):
        """Get or create tenant and provider specific index"""
        return self._ensure_tenant_provider_index_exists(tenant_id, provider_name, model_name, tenant_name)
    
    def add_document(self, tenant_id: int, provider_name: str, model_name: str, document_content: str, 
                    document_name: str, embeddings, metadata: Dict = None, tenant_name: str = None) -> str:
        """Add a single document to the tenant and provider specific vector database"""
        index = self._ensure_tenant_provider_index_exists(tenant_id, provider_name, model_name, tenant_name)
        vector_store = PineconeVectorStore(index=index, embedding=embeddings)
        
        # Prepare document metadata
        doc_metadata = {
            "tenant_id": tenant_id,
            "document_name": document_name,
            "source": "knowledge_base",
            "provider_name": provider_name
        }
        
        # Add any additional metadata
        if metadata:
            doc_metadata.update(metadata)
        
        document = Document(
            page_content=document_content,
            metadata=doc_metadata
        )
        
        document_id = str(uuid4())
        vector_store.add_documents(documents=[document], ids=[document_id])
        return document_id
    
    def add_document_chunks(self, tenant_id: int, provider_name: str, model_name: str,
                          document_chunks: List[Dict], document_name: str, embeddings, 
                          base_metadata: Dict = None, tenant_name: str = None, 
                          is_enabled: bool = True, document_id: int = None) -> List[str]:
        """Add multiple document chunks to the tenant and provider specific vector database"""
        index = self._ensure_tenant_provider_index_exists(tenant_id, provider_name, model_name, tenant_name)
        vector_store = PineconeVectorStore(index=index, embedding=embeddings)
        
        documents = []
        document_ids = []
        
        for chunk in document_chunks:
            # Prepare document metadata
            doc_metadata = {
                "tenant_id": tenant_id,
                "document_name": document_name,
                "source": "knowledge_base",
                "is_enabled": is_enabled,
                "provider_name": provider_name
            }
            
            if document_id is not None:
                doc_metadata["document_id"] = document_id
            
            if base_metadata:
                doc_metadata.update(base_metadata)
            
            if 'metadata' in chunk:
                doc_metadata.update(chunk['metadata'])
            
            document = Document(
                page_content=chunk['content'],
                metadata=doc_metadata
            )
            
            document_id = str(uuid4())
            documents.append(document)
            document_ids.append(document_id)
        
        vector_store.add_documents(documents=documents, ids=document_ids)
        return document_ids
    
    def search_documents(self, tenant_id: int, provider_name: str, model_name: str,
                        query: str, embeddings, k: int = 5, tenant_name: str = None, 
                        enabled_only: bool = True) -> List[Dict]:
        """Search for relevant documents in tenant and provider specific index"""
        index_name = self._get_tenant_provider_index_name(tenant_id, provider_name, tenant_name)
        
        if not self.pc.has_index(index_name):
            return []
        
        index = self.pc.Index(index_name)
        vector_store = PineconeVectorStore(index=index, embedding=embeddings)
        
        search_filter = {
            "tenant_id": tenant_id,
            "provider_name": provider_name
        }
        
        if enabled_only:
            search_filter["is_enabled"] = True
        
        # Use similarity_search_with_score to get scores
        try:
            results = vector_store.similarity_search_with_score(
                query, 
                k=k, 
                filter=search_filter
            )
            
            return [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": score
                }
                for doc, score in results
            ]
        except AttributeError:
            # Fallback to similarity_search if with_score is not available
            results = vector_store.similarity_search(
                query, 
                k=k, 
                filter=search_filter
            )
            
            return [
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": None
                }
                for doc in results
            ]
    
    def update_document_status(self, tenant_id: int, provider_name: str, vector_ids: List[str],
                             is_enabled: bool, tenant_name: str = None, document_id: int = None):
        """Update document status in vector store"""
        index_name = self._get_tenant_provider_index_name(tenant_id, provider_name, tenant_name)
        
        if not self.pc.has_index(index_name):
            return
        
        index = self.pc.Index(index_name)
        
        # Update metadata for each vector
        for vector_id in vector_ids:
            metadata_update = {"is_enabled": is_enabled}
            if document_id is not None:
                metadata_update["document_id"] = document_id
            
            index.update(
                id=vector_id,
                metadata=metadata_update
            )
    
    def delete_document_vectors(self, tenant_id: int, provider_name: str, vector_ids: List[str], 
                              tenant_name: str = None, model_name: str = None):
        """Delete document vectors from the tenant and provider specific index"""
        index_name = self._get_tenant_provider_index_name(tenant_id, provider_name, tenant_name)
        
        if not self.pc.has_index(index_name):
            return
        
        index = self.pc.Index(index_name)
        index.delete(ids=vector_ids)
    
    def delete_tenant_provider_index(self, tenant_id: int, provider_name: str, tenant_name: str = None):
        """Delete the entire index for a tenant and provider"""
        index_name = self._get_tenant_provider_index_name(tenant_id, provider_name, tenant_name)
        
        if self.pc.has_index(index_name):
            self.pc.delete_index(index_name)
    
    def delete_document(self, tenant_id: int, vector_id: str, tenant_name: str = None):
        """Delete a single document from the tenant-specific vector database"""
        index_name = self._get_tenant_index_name(tenant_id, tenant_name)
        
        if self.pc.has_index(index_name):
            index = self.pc.Index(index_name)
            index.delete(ids=[vector_id])
    
    def delete_tenant_documents(self, tenant_id: int, tenant_name: str = None):
        """Delete all documents for a tenant"""
        index_name = self._get_tenant_index_name(tenant_id, tenant_name)
        
        if self.pc.has_index(index_name):
            index = self.pc.Index(index_name)
            index.delete(filter={"tenant_id": tenant_id})
    
    def delete_tenant_index(self, tenant_id: int, tenant_name: str = None):
        """Delete entire tenant index (use with caution)"""
        index_name = self._get_tenant_index_name(tenant_id, tenant_name)
        
        if self.pc.has_index(index_name):
            self.pc.delete_index(index_name)
    
    def get_tenant_document_count(self, tenant_id: int, tenant_name: str = None) -> int:
        """Get count of documents in tenant's index"""
        index_name = self._get_tenant_index_name(tenant_id, tenant_name)
        
        if not self.pc.has_index(index_name):
            return 0
        
        index = self.pc.Index(index_name)
        stats = index.describe_index_stats()
        
        # Get total vector count for the tenant
        return stats.total_vector_count if stats else 0
