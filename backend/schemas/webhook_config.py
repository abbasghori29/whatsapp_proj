from pydantic import BaseModel
from typing import List, Dict, Optional
from datetime import datetime


class WebhookField(BaseModel):
    name: str
    description: str


class SetupInstruction(BaseModel):
    step: int
    instruction: str


class WebhookConfig(BaseModel):
    integration_id: int
    tenant_name: str
    department_name: Optional[str] = None
    platform_number: str
    phone_number_id: str
    webhook_url: str
    verify_token: str
    webhook_fields: List[str]
    setup_instructions: Dict[str, str]


class IntegrationConfig(BaseModel):
    integration_id: int
    department_name: str
    platform_number: str
    phone_number_id: str
    webhook_url: str
    verify_token: str
    is_active: bool


class TenantWebhookConfigs(BaseModel):
    tenant_name: str
    tenant_id: int
    webhook_url: str
    integrations: List[IntegrationConfig]


class WebhookTestResult(BaseModel):
    integration_id: int
    webhook_verified: bool
    test_params: Dict[str, str]
    message: str 