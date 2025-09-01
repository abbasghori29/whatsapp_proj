import secrets
import smtplib
from datetime import datetime, timedelta
from typing import Optional, Tuple
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from models.email_otp import EmailOTP
from models.tenant import Tenant
from config.settings import settings
import redis
from services.logging_service import app_logger

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Initialize Redis client with error handling
try:
    redis_client = redis.Redis(host=settings.redis_host, port=settings.redis_port, db=settings.redis_db)
    redis_client.ping()  # Test connection
    redis_available = True
except Exception as e:
    print(f"Redis not available: {e}. Rate limiting will be disabled.")
    redis_available = False
    redis_client = None

class OTPService:
    def __init__(self):
        self.otp_length = 6
        self.otp_expiry_minutes = 5
        self.max_otp_requests_per_hour = 3
    
    def generate_secure_otp(self) -> str:
        """Generate a cryptographically secure 6-digit OTP"""
        return f"{secrets.randbelow(1000000):06d}"
    
    def hash_otp(self, otp: str) -> str:
        """Hash OTP using bcrypt"""
        return pwd_context.hash(otp)
    
    def verify_otp_hash(self, plain_otp: str, hashed_otp: str) -> bool:
        """Verify OTP against hash"""
        return pwd_context.verify(plain_otp, hashed_otp)
    
    def check_rate_limit(self, email: str) -> Tuple[bool, str]:
        """Check if email has exceeded rate limit"""
        if not redis_available:
            return True, "Rate limiting disabled (Redis not available)"
        
        try:
            key = f"otp_rate_limit:{email}"
            requests = redis_client.get(key)
            
            if requests and int(requests) >= self.max_otp_requests_per_hour:
                return False, f"Rate limit exceeded. Maximum {self.max_otp_requests_per_hour} OTP requests per hour."
            
            # Increment request count
            redis_client.incr(key)
            redis_client.expire(key, 3600)  # 1 hour expiry
            
            return True, "Rate limit check passed"
        except Exception as e:
            print(f"Rate limiting error: {e}. Allowing request.")
            return True, "Rate limiting temporarily disabled"
    
    def create_otp_record(self, db: Session, email: str) -> Tuple[Optional[EmailOTP], str]:
        """Create OTP record in database"""
        try:
            # Check rate limit
            rate_limit_ok, rate_limit_msg = self.check_rate_limit(email)
            if not rate_limit_ok:
                return None, rate_limit_msg
            
            # Generate OTP
            otp = self.generate_secure_otp()
            otp_hash = self.hash_otp(otp)
            
            # Set expiry time
            expires_at = datetime.utcnow() + timedelta(minutes=self.otp_expiry_minutes)
            
            # Create OTP record
            otp_record = EmailOTP(
                email=email,
                otp_hash=otp_hash,
                expires_at=expires_at
            )
            
            db.add(otp_record)
            db.commit()
            db.refresh(otp_record)
            
            # Log OTP creation
            app_logger.log_info("otp_created", f"OTP created for {email}")
            
            return otp_record, otp
            
        except Exception as e:
            db.rollback()
            app_logger.log_error("otp_creation_error", str(e))
            return None, f"Error creating OTP: {str(e)}"
    
    def send_otp_email(self, email: str, otp: str) -> Tuple[bool, str]:
        """Send OTP via email"""
        try:
            # Get tenant name for email personalization
            tenant_name = "WhatsApp CRM"
            
            # Create email message
            msg = MIMEMultipart()
            msg['From'] = settings.email_address
            msg['To'] = email
            msg['Subject'] = f"{tenant_name} - Email Verification Code"
            
            # HTML email body
            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <h2 style="color: #2c3e50;">{tenant_name}</h2>
                    </div>
                    
                    <div style="background-color: #f8f9fa; padding: 30px; border-radius: 10px; margin-bottom: 20px;">
                        <h3 style="color: #2c3e50; margin-bottom: 20px;">Email Verification</h3>
                        <p style="margin-bottom: 20px;">Your verification code is:</p>
                        
                        <div style="background-color: #ffffff; padding: 20px; border-radius: 8px; text-align: center; margin: 20px 0;">
                            <h1 style="color: #3498db; font-size: 32px; letter-spacing: 5px; margin: 0;">{otp}</h1>
                        </div>
                        
                        <p style="color: #7f8c8d; font-size: 14px; margin-top: 20px;">
                            This code will expire in {self.otp_expiry_minutes} minutes.
                        </p>
                    </div>
                    
                    <div style="text-align: center; color: #7f8c8d; font-size: 12px;">
                        <p>If you didn't request this code, please ignore this email.</p>
                        <p>This is an automated message, please do not reply.</p>
                    </div>
                </div>
            </body>
            </html>
            """
            
            # Plain text fallback
            text_body = f"""
            {tenant_name} - Email Verification
            
            Your verification code is: {otp}
            
            This code will expire in {self.otp_expiry_minutes} minutes.
            
            If you didn't request this code, please ignore this email.
            """
            
            msg.attach(MIMEText(html_body, 'html'))
            msg.attach(MIMEText(text_body, 'plain'))
            
            # Send email
            server = smtplib.SMTP(settings.smtp_server, settings.smtp_port)
            server.starttls()
            server.login(settings.email_address, settings.email_password)
            server.send_message(msg)
            server.quit()
            
            app_logger.log_info("otp_email_sent", f"OTP email sent to {email}")
            return True, "Email sent successfully"
            
        except Exception as e:
            app_logger.log_error("otp_email_error", f"Failed to send OTP email: {str(e)}")
            return False, f"Failed to send email: {str(e)}"
    
    def verify_otp(self, db: Session, email: str, otp: str) -> Tuple[bool, str]:
        """Verify OTP and mark as used"""
        try:
            # Find the most recent unused OTP for this email
            otp_record = db.query(EmailOTP).filter(
                EmailOTP.email == email,
                EmailOTP.is_used == False,
                EmailOTP.expires_at > datetime.utcnow()
            ).order_by(EmailOTP.created_at.desc()).first()
            
            if not otp_record:
                return False, "Invalid or expired OTP"
            
            # Verify OTP hash
            if not self.verify_otp_hash(otp, otp_record.otp_hash):
                return False, "Invalid OTP"
            
            # Mark OTP as used
            otp_record.is_used = True
            db.commit()
            
            app_logger.log_info("otp_verified", f"OTP verified for {email}")
            return True, "OTP verified successfully"
            
        except Exception as e:
            db.rollback()
            app_logger.log_error("otp_verification_error", str(e))
            return False, f"Error verifying OTP: {str(e)}"
    
    def resend_otp(self, db: Session, email: str) -> Tuple[bool, str]:
        """Resend OTP with rate limiting"""
        try:
            # Check rate limit
            rate_limit_ok, rate_limit_msg = self.check_rate_limit(email)
            if not rate_limit_ok:
                return False, rate_limit_msg
            
            # Invalidate any existing unused OTPs for this email
            db.query(EmailOTP).filter(
                EmailOTP.email == email,
                EmailOTP.is_used == False
            ).update({"is_used": True})
            
            # Create new OTP
            otp_record, otp = self.create_otp_record(db, email)
            if not otp_record:
                return False, "Failed to create new OTP"
            
            # Send email
            email_sent, email_msg = self.send_otp_email(email, otp)
            if not email_sent:
                return False, email_msg
            
            return True, "OTP resent successfully"
            
        except Exception as e:
            db.rollback()
            app_logger.log_error("otp_resend_error", str(e))
            return False, f"Error resending OTP: {str(e)}" 