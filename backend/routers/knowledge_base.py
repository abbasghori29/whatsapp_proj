from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from models.knowledge_base import KnowledgeBase
from models.tenant import Tenant
from models.ai_config import Model, TenantEmbeddingConfig
from schemas.knowledge_base import (
    KnowledgeBaseCreate, KnowledgeBaseUpdate, KnowledgeBaseResponse,
    FileUploadResponse, KnowledgeBaseListResponse, KnowledgeBaseStats
)
from core.database import get_db
from services.file_processing_service import FileProcessingService
from services.vector_db import VectorDBService
from services.ai_config_service import AIConfigService
from services.logging_service import app_logger
from datetime import datetime
from sqlalchemy import func

router = APIRouter()
file_service = FileProcessingService()

@router.post("/upload", response_model=FileUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    tenant_id: int = Form(...),
    document_name: Optional[str] = Form(None),
    embedding_config_id: int = Form(...),
    db: Session = Depends(get_db)
):
    """Upload and process a document file using a specific embedding provider"""
    
    # Validate tenant exists
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    # Validate embedding config exists and is enabled
    embedding_config = db.query(TenantEmbeddingConfig).filter(
        TenantEmbeddingConfig.id == embedding_config_id,
        TenantEmbeddingConfig.tenant_id == tenant_id,
        TenantEmbeddingConfig.is_enabled == True
    ).first()
    
    if not embedding_config:
        raise HTTPException(
            status_code=400,
            detail="Invalid or disabled embedding configuration"
        )
    
    # Get embedding model details
    model = db.query(Model).filter(Model.id == embedding_config.model_id).first()
    if not model:
        raise HTTPException(status_code=400, detail="Embedding model not found")
    
    # Validate file
    is_valid, error_msg, file_type = file_service.validate_file(file)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)
    
    # Get embedding provider
    ai_service = AIConfigService(db)
    embedding_provider = ai_service.get_ai_provider(tenant_id, "embedding")
    if not embedding_provider:
        raise HTTPException(
            status_code=400,
            detail="Failed to initialize embedding provider"
        )
    
    # Use provided document name or default to filename
    display_name = document_name if document_name else file.filename
    sanitized_filename = file_service.sanitize_filename(file.filename)
    
    # Get file content and size
    file_content = await file.read()
    file_size = len(file_content)
    
    try:
        # Process file content
        document_chunks, total_content_length = await file_service.extract_content_from_bytes(
            file_content, file_type, sanitized_filename
        )
        
        # Create KB record first to get the ID
        kb_document = KnowledgeBase(
            tenant_id=tenant_id,
            document_name=display_name,
            original_filename=sanitized_filename,
            document_type=file_type,
            file_size=file_size,
            content_length=total_content_length,
            chunk_count=len(document_chunks),
            embedding_model_id=model.id,
            embedding_provider_name=model.provider_name
        )
        
        db.add(kb_document)
        db.commit()
        db.refresh(kb_document)
        
        # Create vector embeddings for all chunks
        vector_service = VectorDBService(db, tenant_id=tenant_id)
        vector_ids = vector_service.add_document_chunks(
            tenant_id=tenant_id,
            provider_name=model.provider_name,
            model_name=model.name,
            document_chunks=document_chunks,
            document_name=display_name,
            embeddings=embedding_provider,
            base_metadata={
                "document_type": file_type,
                "original_filename": sanitized_filename,
                "document_id": kb_document.id
            },
            tenant_name=tenant.name,
            is_enabled=True
        )
        
        # Update KB record with vector IDs
        kb_document.vector_ids = vector_ids
        db.commit()
        
        app_logger.log_api_request(
            "POST", 
            "/knowledge-base/upload", 
            extra={
                "document_id": kb_document.id,
                "tenant_id": tenant_id,
                "file_type": file_type,
                "file_size": file_size,
                "chunk_count": len(document_chunks),
                "vector_ids_count": len(vector_ids),
                "provider": model.provider_name,
                "status": "success"
            }
        )
        
        return FileUploadResponse(
            id=kb_document.id,
            message=f"File uploaded and processed successfully. Created {len(document_chunks)} chunks.",
            document_name=display_name,
            chunk_count=len(document_chunks),
            embedding_provider_name=model.provider_name,
            embedding_config_id=embedding_config_id  # Add embedding config ID
        )
        
    except Exception as e:
        # Clean up if document was created
        if 'kb_document' in locals():
            db.delete(kb_document)
            db.commit()
        
        app_logger.log_api_request(
            "UPLOAD_PROCESSING_ERROR",
            "/knowledge-base/upload",
            extra={
                "tenant_id": tenant_id,
                "filename": sanitized_filename,
                "file_type": file_type,
                "error": str(e),
                "provider": model.provider_name
            }
        )
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to process document: {str(e)}"
        )

@router.get("/", response_model=KnowledgeBaseListResponse)
def get_documents(
    tenant_id: int,
    provider_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 20,
    enabled_only: bool = False,  # Changed default to False to return all documents
    db: Session = Depends(get_db)
):
    """Get all documents for a tenant with optional provider filter"""
    
    # Validate tenant exists
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    # Build query with join to get embedding_config_id
    query = db.query(KnowledgeBase).filter(KnowledgeBase.tenant_id == tenant_id)
    
    if provider_id:
        query = query.filter(KnowledgeBase.embedding_model_id == provider_id)
    
    if enabled_only:
        query = query.filter(KnowledgeBase.is_enabled == True)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * page_size
    documents = query.offset(offset).limit(page_size).all()
    
    # Add embedding_config_id to each document with error handling
    for doc in documents:
        try:
            # Find the corresponding TenantEmbeddingConfig
            embedding_config = db.query(TenantEmbeddingConfig).filter(
                TenantEmbeddingConfig.tenant_id == doc.tenant_id,
                TenantEmbeddingConfig.model_id == doc.embedding_model_id
            ).first()
            doc.embedding_config_id = embedding_config.id if embedding_config else None
        except Exception as e:
            # If there's an error getting embedding_config_id, set it to None and continue
            doc.embedding_config_id = None
            # Log the error for debugging
            print(f"Warning: Could not get embedding_config_id for document {doc.id}: {str(e)}")
    
    return KnowledgeBaseListResponse(
        documents=documents,
        total=total,
        page=page,
        page_size=page_size
    )

@router.get("/stats", response_model=KnowledgeBaseStats)
def get_knowledge_base_stats(
    tenant_id: int,
    db: Session = Depends(get_db)
):
    """Get statistics about the knowledge base"""
    
    # Validate tenant exists
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    # Get base stats
    base_query = db.query(KnowledgeBase).filter(KnowledgeBase.tenant_id == tenant_id)
    total_documents = base_query.count()
    total_chunks = base_query.with_entities(func.sum(KnowledgeBase.chunk_count)).scalar() or 0
    enabled_documents = base_query.filter(KnowledgeBase.is_enabled == True).count()
    
    # Get provider-specific stats
    provider_stats = []
    providers = db.query(KnowledgeBase.embedding_model_id).filter(
        KnowledgeBase.tenant_id == tenant_id
    ).distinct().all()
    
    for (provider_id,) in providers:
        provider_query = base_query.filter(KnowledgeBase.embedding_model_id == provider_id)
        # Get provider name from the model
        model = db.query(Model).filter(Model.id == provider_id).first()
        provider_name = model.provider_name if model else f"Model {provider_id}"
        
        provider_stats.append({
            "provider_id": provider_id,
            "provider_name": provider_name,
            "document_count": provider_query.count(),
            "total_chunks": provider_query.with_entities(func.sum(KnowledgeBase.chunk_count)).scalar() or 0,
            "enabled_documents": provider_query.filter(KnowledgeBase.is_enabled == True).count()
        })
    
    return {
        "total_documents": total_documents,
        "total_chunks": total_chunks,
        "enabled_documents": enabled_documents,
        "providers": provider_stats
    }

@router.get("/{document_id}", response_model=KnowledgeBaseResponse)
def get_document(document_id: int, db: Session = Depends(get_db)):
    """Get a specific document by ID"""
    document = db.query(KnowledgeBase).filter(KnowledgeBase.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Add embedding_config_id with error handling
    try:
        embedding_config = db.query(TenantEmbeddingConfig).filter(
            TenantEmbeddingConfig.tenant_id == document.tenant_id,
            TenantEmbeddingConfig.model_id == document.embedding_model_id
        ).first()
        document.embedding_config_id = embedding_config.id if embedding_config else None
    except Exception as e:
        # If there's an error getting embedding_config_id, set it to None
        document.embedding_config_id = None
        # Log the error for debugging
        print(f"Warning: Could not get embedding_config_id for document {document.id}: {str(e)}")
    
    return document

@router.put("/{document_id}", response_model=KnowledgeBaseResponse)
def update_document(
    document_id: int, 
    update_data: KnowledgeBaseUpdate, 
    db: Session = Depends(get_db)
):
    """Update document metadata"""
    document = db.query(KnowledgeBase).filter(KnowledgeBase.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Get tenant for vector operations
    tenant = db.query(Tenant).filter(Tenant.id == document.tenant_id).first()
    
    # Check if is_enabled is being updated
    update_dict = update_data.dict(exclude_unset=True)
    is_enabled_changed = 'is_enabled' in update_dict and update_dict['is_enabled'] != document.is_enabled
    
    # Update provided fields
    for field, value in update_dict.items():
        setattr(document, field, value)
    
    document.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(document)
    
    # Update Pinecone vectors if is_enabled status changed
    if is_enabled_changed and document.vector_ids and tenant:
        vector_service = VectorDBService(db, tenant_id=document.tenant_id)
        vector_service.update_document_status(
            tenant_id=document.tenant_id,
            provider_name=document.embedding_provider_name,
            vector_ids=document.vector_ids,
            is_enabled=document.is_enabled,
            tenant_name=tenant.name,
            document_id=document.id
        )
    
    app_logger.log_api_request(
        "PUT",
        f"/knowledge-base/{document_id}",
        extra={
            "document_id": document_id,
            "updated_fields": list(update_dict.keys()),
            "is_enabled_changed": is_enabled_changed,
            "provider": document.embedding_provider_name
        }
    )
    
    return document

@router.delete("/{document_id}")
def delete_document(document_id: int, db: Session = Depends(get_db)):
    """Delete a document and its vector embeddings"""
    document = db.query(KnowledgeBase).filter(KnowledgeBase.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Get tenant for vector database cleanup
    tenant = db.query(Tenant).filter(Tenant.id == document.tenant_id).first()
    
    # Delete from vector database if vector_ids exist
    if document.vector_ids and tenant:
        vector_service = VectorDBService(db, tenant_id=document.tenant_id)
        vector_service.delete_document_vectors(
            tenant_id=document.tenant_id,
            provider_name=document.embedding_provider_name,
            vector_ids=document.vector_ids,
            tenant_name=tenant.name
        )
    
    # Delete from database
    db.delete(document)
    db.commit()
    
    app_logger.log_api_request(
        "DELETE",
        f"/knowledge-base/{document_id}",
        extra={
            "document_id": document_id,
            "tenant_id": document.tenant_id,
            "provider": document.embedding_provider_name,
            "chunks_deleted": len(document.vector_ids) if document.vector_ids else 0
        }
    )
    
    return {"message": "Document deleted successfully"}

@router.delete("/tenant/{tenant_id}/provider/{provider_id}/reset")
def reset_tenant_provider_knowledge_base(
    tenant_id: int,
    provider_id: int,
    confirm: bool = False,
    db: Session = Depends(get_db)
):
    """Reset/Delete tenant's knowledge base for a specific provider"""
    
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="This action will delete ALL documents and vectors for this provider. Add ?confirm=true to proceed."
        )
    
    # Validate tenant exists
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    # Validate provider exists
    provider_model = db.query(Model).filter(Model.id == provider_id).first()
    if not provider_model:
        raise HTTPException(status_code=404, detail="Provider model not found")
    
    try:
        # Delete all documents from database for this provider
        deleted_docs = db.query(KnowledgeBase).filter(
            KnowledgeBase.tenant_id == tenant_id,
            KnowledgeBase.embedding_model_id == provider_id
        ).count()
        
        db.query(KnowledgeBase).filter(
            KnowledgeBase.tenant_id == tenant_id,
            KnowledgeBase.embedding_model_id == provider_id
        ).delete()
        
        # Delete Pinecone index for this provider
        vector_service = VectorDBService(db, tenant_id=tenant_id)
        vector_service.delete_tenant_provider_index(tenant_id, provider_model.provider_name, tenant.name)
        
        db.commit()
        
        app_logger.log_api_request(
            "DELETE",
            f"/knowledge-base/tenant/{tenant_id}/provider/{provider_id}/reset",
            extra={
                "tenant_id": tenant_id,
                "provider_id": provider_id,
                "provider_name": provider_model.provider_name,
                "deleted_documents": deleted_docs,
                "status": "success"
            }
        )
        
        return {
            "message": f"Knowledge base reset successfully for tenant '{tenant.name}' and provider '{provider_model.provider_name}'",
            "tenant_id": tenant_id,
            "provider_id": provider_id,
            "provider_name": provider_model.provider_name,
            "deleted_documents": deleted_docs,
            "status": "reset_complete"
        }
        
    except Exception as e:
        db.rollback()
        app_logger.log_api_request(
            "KNOWLEDGE_BASE_RESET_ERROR",
            f"/knowledge-base/tenant/{tenant_id}/provider/{provider_id}/reset",
            extra={
                "tenant_id": tenant_id,
                "provider_id": provider_id,
                "provider_name": provider_model.provider_name,
                "error": str(e)
            }
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to reset knowledge base: {str(e)}"
        ) 