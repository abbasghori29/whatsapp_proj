from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class SendOTPRequest(BaseModel):
    email: EmailStr

class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: str

class ResendOTPRequest(BaseModel):
    email: EmailStr

class OTPResponse(BaseModel):
    message: str
    success: bool
    email: str

class OTPVerificationResponse(BaseModel):
    message: str
    success: bool
    email: str
    is_verified: bool 