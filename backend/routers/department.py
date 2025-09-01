from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from models.tenant import Department
from schemas.tenant import DepartmentCreate, DepartmentResponse
from core.database import get_db
from services.logging_service import app_logger

router = APIRouter()

@router.get("/", response_model=List[DepartmentResponse])
def get_departments(tenant_id: int, skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    """Get all departments for a specific tenant"""
    departments = db.query(Department).filter(Department.tenant_id == tenant_id).offset(skip).limit(limit).all()
    return departments

@router.get("/{department_id}", response_model=DepartmentResponse)
def get_department(department_id: int, db: Session = Depends(get_db)):
    """Get a specific department by ID"""
    department = db.query(Department).filter(Department.id == department_id).first()
    if not department:
        raise HTTPException(status_code=404, detail="Department not found")
    return department

@router.post("/", response_model=DepartmentResponse)
def create_department(department: DepartmentCreate, db: Session = Depends(get_db)):
    """Create a new department"""
    # Check if department number already exists
    existing_department = db.query(Department).filter(Department.department_number == department.department_number).first()
    if existing_department:
        raise HTTPException(status_code=400, detail="Department number already exists")
    
    db_department = Department(**department.dict())
    db.add(db_department)
    db.commit()
    db.refresh(db_department)
    
    app_logger.log_api_request("POST", "/department/create", extra={"department_id": db_department.id, "tenant_id": department.tenant_id})
    return db_department

@router.put("/{department_id}", response_model=DepartmentResponse)
def update_department(department_id: int, department: DepartmentCreate, db: Session = Depends(get_db)):
    """Update an existing department"""
    db_department = db.query(Department).filter(Department.id == department_id).first()
    if not db_department:
        raise HTTPException(status_code=404, detail="Department not found")
    
    # Check if new department number conflicts with existing ones (excluding current department)
    existing_department = db.query(Department).filter(
        Department.department_number == department.department_number,
        Department.id != department_id
    ).first()
    if existing_department:
        raise HTTPException(status_code=400, detail="Department number already exists")
    
    # Update fields
    for field, value in department.dict().items():
        setattr(db_department, field, value)
    
    db.commit()
    db.refresh(db_department)
    
    app_logger.log_api_request("PUT", f"/department/{department_id}", extra={"department_id": department_id})
    return db_department

@router.delete("/{department_id}")
def delete_department(department_id: int, db: Session = Depends(get_db)):
    """Delete a department"""
    db_department = db.query(Department).filter(Department.id == department_id).first()
    if not db_department:
        raise HTTPException(status_code=404, detail="Department not found")
    
    db.delete(db_department)
    db.commit()
    
    app_logger.log_api_request("DELETE", f"/department/{department_id}", extra={"department_id": department_id})
    return {"message": "Department deleted successfully"} 