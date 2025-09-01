from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

class PermissionCategoryResponse(BaseModel):
    roles: List[Dict[str, Any]]

class UserPermissionsResponse(BaseModel):
    user_id: int
    user_role: Dict[str, Any]
    permissions: List[str]
    custom_permissions: List[str]

 