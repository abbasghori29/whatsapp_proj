# Schema package
from .tenant import TenantCreate, TenantResponse, DepartmentCreate, DepartmentResponse
from .user import UserCreate, UserResponse, UserUpdate

from .permission import PermissionCategoryResponse, UserPermissionsResponse
from .role import RoleCreate, RoleUpdate, RoleResponse
from .ai_config import *
from .knowledge_base import *
