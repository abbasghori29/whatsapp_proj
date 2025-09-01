import os
import tempfile
from typing import List, Dict, Any, Optional, Tuple
from fastapi import UploadFile, HTTPException
from langchain_community.document_loaders import PyPDFLoader, UnstructuredWordDocumentLoader
from langchain_community.document_loaders.csv_loader import CSVLoader
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
import io
from services.logging_service import app_logger

class FileProcessingService:
    """Service for processing and extracting content from uploaded files"""
    
    SUPPORTED_TYPES = {
        'application/pdf': 'pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
        'application/msword': 'doc',
        'text/csv': 'csv',
        'application/csv': 'csv'
    }
    
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    
    def __init__(self):
        # Initialize text splitter for chunking large documents
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", " ", ""]
        )
    
    def validate_file(self, file: UploadFile) -> Tuple[bool, str, str]:
        """
        Validate uploaded file type and size
        Returns: (is_valid, error_message, detected_type)
        """
        # Check file size
        if hasattr(file, 'size') and file.size and file.size > self.MAX_FILE_SIZE:
            return False, f"File size exceeds maximum limit of {self.MAX_FILE_SIZE // (1024*1024)}MB", ""
        
        # Check file type by content type
        content_type = file.content_type
        if content_type not in self.SUPPORTED_TYPES:
            # Also check by file extension as fallback
            if file.filename:
                ext = file.filename.lower().split('.')[-1]
                if ext in ['pdf', 'docx', 'doc', 'csv']:
                    detected_type = 'docx' if ext in ['doc', 'docx'] else ext
                    return True, "", detected_type
            
            return False, f"Unsupported file type. Supported types: PDF, Word (docx), CSV", ""
        
        detected_type = self.SUPPORTED_TYPES[content_type]
        return True, "", detected_type
    
    async def extract_content_from_file(self, file: UploadFile, file_type: str) -> Tuple[List[Dict], int]:
        """
        Extract text content from uploaded file
        Returns: (list_of_document_chunks, total_content_length)
        """
        try:
            # Read file content
            content = await file.read()
            return await self.extract_content_from_bytes(content, file_type, file.filename)
                    
        except Exception as e:
            app_logger.log_api_request(
                "FILE_PROCESSING_ERROR", 
                f"extract_content_{file_type}", 
                extra={
                    "filename": file.filename, 
                    "error": str(e),
                    "file_type": file_type
                }
            )
            raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")
    
    async def extract_content_from_bytes(self, file_content: bytes, file_type: str, filename: str = "unknown") -> Tuple[List[Dict], int]:
        """
        Extract text content from file bytes and return as chunks
        Returns: (list_of_document_chunks, total_content_length)
        """
        try:
            # Create temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_type}') as temp_file:
                temp_file.write(file_content)
                temp_file_path = temp_file.name
            
            try:
                # Extract content based on file type
                if file_type == 'pdf':
                    document_chunks = await self._extract_pdf_content_chunked(temp_file_path, filename)
                elif file_type in ['docx', 'doc']:
                    document_chunks = await self._extract_word_content_chunked(temp_file_path, filename)
                elif file_type == 'csv':
                    document_chunks = await self._extract_csv_content_as_documents(temp_file_path, filename)
                else:
                    raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_type}")
                
                # Calculate total content length
                total_content_length = sum(len(chunk['content']) for chunk in document_chunks)
                
                app_logger.log_api_request(
                    "FILE_PROCESSING", 
                    f"extract_content_{file_type}", 
                    extra={
                        "filename": filename, 
                        "total_content_length": total_content_length,
                        "chunks_count": len(document_chunks),
                        "file_type": file_type
                    }
                )
                
                return document_chunks, total_content_length
                
            finally:
                # Clean up temporary file
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                    
        except Exception as e:
            app_logger.log_api_request(
                "FILE_PROCESSING_ERROR", 
                f"extract_content_{file_type}", 
                extra={
                    "filename": filename, 
                    "error": str(e),
                    "file_type": file_type
                }
            )
            raise Exception(f"Error processing file: {str(e)}")
    
    async def _extract_pdf_content_chunked(self, file_path: str, filename: str) -> List[Dict]:
        """Extract content from PDF file and return as chunks"""
        try:
            loader = PyPDFLoader(file_path)
            pages = []
            
            # Use async loading as shown in the user's reference
            async for page in loader.alazy_load():
                pages.append(page)
            
            # Combine all pages content
            full_content = "\n\n".join([page.page_content for page in pages])
            
            # Split into chunks
            chunks = self.text_splitter.split_text(full_content)
            
            # Create document chunks with metadata
            document_chunks = []
            for i, chunk in enumerate(chunks):
                document_chunks.append({
                    'content': chunk,
                    'metadata': {
                        'source': filename,
                        'document_type': 'pdf',
                        'chunk_index': i,
                        'total_chunks': len(chunks)
                    }
                })
            
            return document_chunks
            
        except Exception as e:
            raise Exception(f"Error extracting PDF content: {str(e)}")
    
    async def _extract_word_content_chunked(self, file_path: str, filename: str) -> List[Dict]:
        """Extract content from Word document and return as chunks"""
        try:
            loader = UnstructuredWordDocumentLoader(file_path)
            data = loader.load()
            
            # Combine all document parts
            full_content = "\n\n".join([doc.page_content for doc in data])
            
            # Split into chunks
            chunks = self.text_splitter.split_text(full_content)
            
            # Create document chunks with metadata
            document_chunks = []
            for i, chunk in enumerate(chunks):
                document_chunks.append({
                    'content': chunk,
                    'metadata': {
                        'source': filename,
                        'document_type': 'docx',
                        'chunk_index': i,
                        'total_chunks': len(chunks)
                    }
                })
            
            return document_chunks
            
        except Exception as e:
            raise Exception(f"Error extracting Word document content: {str(e)}")
    
    async def _extract_csv_content_as_documents(self, file_path: str, filename: str) -> List[Dict]:
        """Extract content from CSV file with each row as a separate document"""
        try:
            # Initialize the CSVLoader
            loader = CSVLoader(file_path=file_path)
            documents = loader.load()
            
            # Create document chunks from CSV rows
            document_chunks = []
            for i, doc in enumerate(documents):
                # Flatten and clean metadata for Pinecone compatibility
                clean_metadata = {
                    'source': filename,
                    'document_type': 'csv',
                    'row_index': i,
                    'total_rows': len(documents)
                }
                
                # Add original metadata as flattened strings
                if hasattr(doc, 'metadata') and doc.metadata:
                    for key, value in doc.metadata.items():
                        # Convert all values to strings to ensure Pinecone compatibility
                        if isinstance(value, (str, int, float, bool)):
                            clean_metadata[f"csv_{key}"] = str(value)
                        elif isinstance(value, list):
                            # Convert list to comma-separated string
                            clean_metadata[f"csv_{key}"] = ", ".join(str(v) for v in value)
                
                document_chunks.append({
                    'content': doc.page_content,
                    'metadata': clean_metadata
                })
            
            return document_chunks
            
        except Exception as e:
            raise Exception(f"Error extracting CSV content: {str(e)}")
    
    def get_file_size(self, content: bytes) -> int:
        """Get file size in bytes"""
        return len(content)
    
    def sanitize_filename(self, filename: str) -> str:
        """Sanitize filename for safe storage"""
        if not filename:
            return "unknown_file"
        
        # Remove or replace problematic characters
        import re
        # Keep only alphanumeric, dots, hyphens, underscores
        sanitized = re.sub(r'[^a-zA-Z0-9.\-_]', '_', filename)
        
        # Limit length
        if len(sanitized) > 255:
            name_part = sanitized[:240]
            ext_part = sanitized[-10:] if '.' in sanitized[-15:] else ''
            sanitized = name_part + ext_part
        
        return sanitized 