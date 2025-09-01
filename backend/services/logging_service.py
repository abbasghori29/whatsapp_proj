import sys
from loguru import logger
from config.settings import settings
from typing import Dict, Any
import json

class LoggingService:
    def __init__(self):
        self.setup_logging()
    
    def setup_logging(self):
        """Setup loguru logging configuration"""
        logger.remove()  # Remove default handler
        
        # Console handler
        logger.add(
            sys.stderr,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
            level=settings.log_level,
            colorize=True
        )
        
        # File handler
        logger.add(
            "logs/app.log",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
            level=settings.log_level,
            rotation="10 MB",
            retention="30 days",
            compression="zip"
        )
        
        # JSON file handler for structured logs
        logger.add(
            "logs/app.json",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
            level=settings.log_level,
            rotation="10 MB",
            retention="30 days",
            serialize=True
        )
    
    def log_api_request(self, method: str, path: str, tenant_id: int = None, user_id: int = None, extra: Dict[str, Any] = None):
        """Log API request"""
        log_data = {
            "event": "api_request",
            "method": method,
            "path": path,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "extra": extra or {}
        }
        logger.info(json.dumps(log_data))
    
    def log_message_sent(self, tenant_id: int, from_number: str, to_number: str, message_type: str, success: bool):
        """Log message sent"""
        log_data = {
            "event": "message_sent",
            "tenant_id": tenant_id,
            "from_number": from_number,
            "to_number": to_number,
            "message_type": message_type,
            "success": success
        }
        logger.info(json.dumps(log_data))
    
    def log_message_received(self, tenant_id: int, from_number: str, message_type: str, content_length: int):
        """Log message received"""
        log_data = {
            "event": "message_received",
            "tenant_id": tenant_id,
            "from_number": from_number,
            "message_type": message_type,
            "content_length": content_length
        }
        logger.info(json.dumps(log_data))
    
    def log_ai_interaction(self, tenant_id: int, provider: str, model: str, input_tokens: int, output_tokens: int, success: bool):
        """Log AI interaction"""
        log_data = {
            "event": "ai_interaction",
            "tenant_id": tenant_id,
            "provider": provider,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "success": success
        }
        logger.info(json.dumps(log_data))
    
    def log_error(self, error_type: str, error_message: str, tenant_id: int = None, user_id: int = None, extra: Dict[str, Any] = None):
        """Log error"""
        log_data = {
            "event": "error",
            "error_type": error_type,
            "error_message": error_message,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "extra": extra or {}
        }
        logger.error(json.dumps(log_data))
    
    def log_warning(self, warning_type: str, warning_message: str, tenant_id: int = None, user_id: int = None, extra: Dict[str, Any] = None):
        """Log warning"""
        log_data = {
            "event": "warning",
            "warning_type": warning_type,
            "warning_message": warning_message,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "extra": extra or {}
        }
        logger.warning(json.dumps(log_data))
    
    def log_info(self, info_type: str, info_message: str, tenant_id: int = None, user_id: int = None, extra: Dict[str, Any] = None):
        """Log info"""
        log_data = {
            "event": "info",
            "info_type": info_type,
            "info_message": info_message,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "extra": extra or {}
        }
        logger.info(json.dumps(log_data))

# Global logger instance
app_logger = LoggingService()
