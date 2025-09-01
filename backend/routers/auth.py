from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from core.database import get_db
from models.tenant import Tenant
from models.user import User
from schemas.email_otp import (
    SendOTPRequest, 
    VerifyOTPRequest, 
    ResendOTPRequest,
    OTPResponse,
    OTPVerificationResponse
)
from services.otp_service import OTPService
from services.logging_service import app_logger

router = APIRouter(tags=["OTP Authentication"])
otp_service = OTPService()

@router.post("/send-otp", response_model=OTPResponse)
async def send_otp(request: SendOTPRequest, db: Session = Depends(get_db)):
    """Send OTP to email address"""
    try:
        # Create OTP record
        otp_record, otp = otp_service.create_otp_record(db, request.email)
        if not otp_record:
            raise HTTPException(status_code=400, detail="Failed to create OTP")
        
        # Send OTP email
        email_sent, email_msg = otp_service.send_otp_email(request.email, otp)
        if not email_sent:
            raise HTTPException(status_code=500, detail=email_msg)
        
        return OTPResponse(
            message="OTP sent successfully",
            success=True,
            email=request.email
        )
        
    except HTTPException:
        raise
    except Exception as e:
        app_logger.log_error("send_otp_error", str(e))
        raise HTTPException(status_code=500, detail="Error sending OTP")

@router.post("/verify-otp", response_model=OTPVerificationResponse)
async def verify_otp(request: VerifyOTPRequest, db: Session = Depends(get_db)):
    """Verify OTP and optionally mark user as verified"""
    try:
        # Verify OTP
        is_valid, message = otp_service.verify_otp(db, request.email, request.otp)
        
        if not is_valid:
            return OTPVerificationResponse(
                message=message,
                success=False,
                email=request.email,
                is_verified=False
            )
        
        # Optionally mark user as verified if they exist
        user = db.query(User).filter(
            User.email == request.email
        ).first()
        
        is_verified = False
        if user:
            user.is_verified = True
            db.commit()
            is_verified = True
        
        return OTPVerificationResponse(
            message="OTP verified successfully",
            success=True,
            email=request.email,
            is_verified=is_verified
        )
        
    except HTTPException:
        raise
    except Exception as e:
        app_logger.log_error("verify_otp_error", str(e))
        raise HTTPException(status_code=500, detail="Error verifying OTP")

@router.post("/resend-otp", response_model=OTPResponse)
async def resend_otp(request: ResendOTPRequest, db: Session = Depends(get_db)):
    """Resend OTP to email address"""
    try:
        # Resend OTP
        success, message = otp_service.resend_otp(db, request.email)
        
        if not success:
            raise HTTPException(status_code=400, detail=message)
        
        return OTPResponse(
            message="OTP resent successfully",
            success=True,
            email=request.email
        )
        
    except HTTPException:
        raise
    except Exception as e:
        app_logger.log_error("resend_otp_error", str(e))
        raise HTTPException(status_code=500, detail="Error resending OTP")

@router.get("/otp-status/{email}")
async def get_otp_status(email: str, db: Session = Depends(get_db)):
    """Get OTP status for an email (for debugging/monitoring)"""
    try:
        from models.email_otp import EmailOTP
        from datetime import datetime
        
        # Get recent OTP records
        recent_otps = db.query(EmailOTP).filter(
            EmailOTP.email == email
        ).order_by(EmailOTP.created_at.desc()).limit(5).all()
        
        otp_status = []
        for otp in recent_otps:
            otp_status.append({
                "id": otp.id,
                "created_at": otp.created_at.isoformat() if otp.created_at else None,
                "expires_at": otp.expires_at.isoformat() if otp.expires_at else None,
                "is_used": otp.is_used,
                "is_expired": otp.expires_at < datetime.utcnow() if otp.expires_at else True
            })
        
        return {
            "email": email,
            "recent_otps": otp_status
        }
        
    except HTTPException:
        raise
    except Exception as e:
        app_logger.log_error("otp_status_error", str(e))
        raise HTTPException(status_code=500, detail="Error getting OTP status") 