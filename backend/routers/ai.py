from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import re
from models.ai_config import APIKey, Model, TenantLLMConfig, TenantEmbeddingConfig, TenantPrompt
from models.tenant import Tenant
from schemas.ai_config import BotResponseRequest, BotResponseResponse
from services.ai_config_service import AIConfigService
from core.database import get_db
from services.logging_service import app_logger
from datetime import datetime

router = APIRouter()

def convert_to_whatsapp_format(text):
    """Convert text formatting to WhatsApp-compatible format"""
    # Convert bold: **text** → *text*
    text = re.sub(r"\*\*(.*?)\*\*", r"*\1*", text)
    # Convert strikethrough: ~~text~~ → ~text~
    text = re.sub(r"~~(.*?)~~", r"~\1~", text)
    # Code block or inline code: `text` stays the same
    return text

def get_default_prompt(tenant_name: str) -> str:
    """Generate default prompt using tenant name"""
    return f"You are a helpful assistant for {tenant_name}. You provide friendly, professional, and accurate assistance to users. Always be polite, clear, and helpful in your responses."

@router.post("/bot-response", response_model=BotResponseResponse)
def get_bot_response(request: BotResponseRequest, db: Session = Depends(get_db)):
    """Get bot response using tenant's enabled LLM and embedding models with RAG"""
    # Validate tenant exists
    tenant = db.query(Tenant).filter(Tenant.id == request.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    ai_service = AIConfigService(db)
    
    # Get LLM provider
    llm_provider = ai_service.get_ai_provider(request.tenant_id, "llm")
    if not llm_provider:
        raise HTTPException(
            status_code=400, 
            detail="No enabled LLM configuration found for this tenant. Please enable an LLM configuration first."
        )
    
    # Get embedding provider for knowledge base search
    embedding_provider = ai_service.get_ai_provider(request.tenant_id, "embedding")
    
    # Search knowledge base for relevant context
    context_text = "No additional context available."
    relevant_docs = []
    
    if embedding_provider:
        try:
            from services.vector_db import VectorDBService
            vector_service = VectorDBService(db, tenant_id=request.tenant_id)
            
            # Get embedding model info for the search
            embedding_config = db.query(TenantEmbeddingConfig).filter(
                TenantEmbeddingConfig.tenant_id == request.tenant_id,
                TenantEmbeddingConfig.is_enabled == True
            ).first()
            
            if embedding_config:
                embedding_model = db.query(Model).filter(Model.id == embedding_config.model_id).first()
                
                # Search for relevant documents in tenant's knowledge base
                relevant_docs = vector_service.search_documents(
                    tenant_id=request.tenant_id,
                    provider_name=embedding_model.provider_name,
                    model_name=embedding_model.name,
                    query=request.question,
                    embeddings=embedding_provider,
                    k=3,  # Get top 3 most relevant chunks
                    tenant_name=tenant.name,
                    enabled_only=True  # Only search enabled documents
                )
                
                if relevant_docs:
                    # Combine relevant document chunks into context
                    context_chunks = []
                    for i, doc in enumerate(relevant_docs):
                        chunk_text = f"Document {i+1}: {doc['content']}"
                        if 'metadata' in doc and 'source' in doc['metadata']:
                            chunk_text = f"From {doc['metadata']['source']}: {doc['content']}"
                        context_chunks.append(chunk_text)
                    
                    context_text = "\n\n".join(context_chunks)
            else:
                relevant_docs = []
                
        except Exception as e:
            app_logger.log_api_request(
                "KNOWLEDGE_BASE_SEARCH_ERROR",
                "/ai/bot-response",
                extra={
                    "tenant_id": request.tenant_id,
                    "error": str(e)
                }
            )
            # Continue without context if search fails
            context_text = "Knowledge base search failed, proceeding without additional context."
            relevant_docs = []
    
    # Get tenant's prompt (if any)
    tenant_prompt = db.query(TenantPrompt).filter(
        TenantPrompt.tenant_id == request.tenant_id
    ).first()
    
    try:
        # Get model info for response metadata
        llm_config = db.query(TenantLLMConfig).filter(
            TenantLLMConfig.tenant_id == request.tenant_id,
            TenantLLMConfig.is_enabled == True
        ).first()
        model = db.query(Model).filter(Model.id == llm_config.model_id).first()
        
        # Use tenant's custom prompt if available, otherwise use default prompt with tenant name
        if tenant_prompt:
            system_prompt = tenant_prompt.system_prompt
            prompt_source = "custom"
        else:
            system_prompt = get_default_prompt(tenant.name)
            prompt_source = "default"
        
        # Use the AI provider service to generate response WITH context from knowledge base
        response_text = llm_provider.generate_response_with_prompt(
            system_prompt=system_prompt,
            user_message=request.question,
            context=context_text
        )
        
        # Format for WhatsApp
        formatted_response = convert_to_whatsapp_format(response_text)
        
        # Log knowledge base usage
        app_logger.log_api_request(
            "POST",
            "/ai/bot-response",
            extra={
                "tenant_id": request.tenant_id,
                "knowledge_base_used": len(relevant_docs) > 0,
                "context_sources": len(relevant_docs),
                "has_embedding_service": embedding_provider is not None
            }
        )
        
        return {
            "tenant_id": request.tenant_id,
            "question": request.question,
            "response": formatted_response,
            "model_used": {
                "name": model.name,
                "provider": model.provider_name,
                "temperature": float(llm_config.temperature)
            },
            "prompt_used": {
                "id": tenant_prompt.id if tenant_prompt else None,
                "source": prompt_source,
                "content": system_prompt if prompt_source == "default" else None
            },
            "knowledge_base_used": len(relevant_docs) > 0,
            "context_sources": [
                {
                    "source": doc.get('metadata', {}).get('source', 'unknown'),
                    "score": doc.get('score', 0)
                } for doc in relevant_docs
            ],
            "embedding_available": embedding_provider is not None,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error generating response: {str(e)}"
        )
