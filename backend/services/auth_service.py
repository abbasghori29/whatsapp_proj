import smtplib
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from passlib.context import CryptContext
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from config.settings import settings
from models.user import User
from models.tenant import Tenant
import redis

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
redis_client = redis.Redis(host=settings.redis_host, port=settings.redis_port, db=settings.redis_db)

class AuthService:
    def __init__(self):
        self.secret_key = settings.jwt_secret_key
        self.algorithm = settings.jwt_algorithm
        self.access_token_expire_minutes = settings.jwt_access_token_expire_minutes
        
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify password against hash"""
        return pwd_context.verify(plain_password, hashed_password)
    
    def get_password_hash(self, password: str) -> str:
        """Hash password"""
        return pwd_context.hash(password)
    
    def generate_tenant_secret_code(self) -> str:
        """Generate a secure tenant secret code"""
        return secrets.token_urlsafe(32)
    
    def create_access_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """Create JWT access token"""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify JWT token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except JWTError:
            return None
    
    def validate_tenant_secret_code(self, db: Session, tenant_secret_code: str) -> Optional[Tenant]:
        """Validate tenant secret code and return tenant if valid"""
        tenant = db.query(Tenant).filter(Tenant.tenant_secret_code == tenant_secret_code).first()
        return tenant
    
    def get_user_tenant_mappings(self, db: Session, user_id: int) -> List[int]:
        """Get all tenant IDs that a user has access to"""
        # Since we removed TenantAgent table, users are now directly associated with tenants
        # through the User model's tenant_id field
        user = db.query(User).filter(User.id == user_id).first()
        if user and user.tenant_id:
            return [user.tenant_id]
        return []
    
    def authenticate_user(self, db: Session, email: str, password: str) -> Optional[User]:
        """Authenticate user with email and password"""
        user = db.query(User).filter(User.email == email).first()
        if not user:
            return None
        if not self.verify_password(password, user.password_hash):
            return None
        return user
    
    def authenticate_user_with_tenant_code(self, db: Session, email: str, password: str, tenant_secret_code: str) -> Optional[tuple[User, Tenant]]:
        """Authenticate user with email, password, and tenant secret code"""
        # First authenticate the user
        user = self.authenticate_user(db, email, password)
        if not user:
            return None
        
        # Validate the tenant secret code
        tenant = self.validate_tenant_secret_code(db, tenant_secret_code)
        if not tenant:
            return None
        
        return user, tenant
    
    def generate_otp(self, email: str) -> str:
        """Generate and store OTP for email verification"""
        otp = f"{secrets.randbelow(1000000):06d}"
        redis_client.setex(f"otp:{email}", 300, otp)  # 5 minute expiry
        return otp
    
    def verify_otp(self, email: str, otp: str) -> bool:
        """Verify OTP"""
        stored_otp = redis_client.get(f"otp:{email}")
        if stored_otp and stored_otp.decode() == otp:
            redis_client.delete(f"otp:{email}")
            return True
        return False
    
    def send_otp_email(self, email: str, otp: str) -> bool:
        """Send OTP via email"""
        try:
            msg = MIMEMultipart()
            msg['From'] = settings.email_address
            msg['To'] = email
            msg['Subject'] = "WhatsApp CRM - Email Verification"
            
            body = f"""
            Your verification code is: {otp}
            
            This code will expire in 5 minutes.
            
            If you didn't request this code, please ignore this email.
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(settings.smtp_server, settings.smtp_port)
            server.starttls()
            server.login(settings.email_address, settings.email_password)
            text = msg.as_string()
            server.sendmail(settings.email_address, email, text)
            server.quit()
            
            return True
        except Exception as e:
            print(f"Failed to send email: {e}")
            return False
