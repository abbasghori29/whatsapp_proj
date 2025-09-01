from sqlalchemy.orm import Session
from models.permission import Role
from services.logging_service import app_logger

class RoleSeedingService:
    """Service to automatically seed predefined roles in the database on app startup"""
    
    @staticmethod
    def seed_roles(db: Session) -> bool:
        """Seed the database with predefined roles if they don't exist"""
        try:
            predefined_roles = [
                {
                    "name": "Admin",
                    "description": "Owner of the Organizational Account. Full and Complete Access.",
                    "permissions": [
                        "CRUD_Managers",
                        "CRUD_DepartmentHeads", 
                        "CRUD_Agents",
                        "CRUD_Team",
                        "CRUD_Knowledgebase",
                        "Manage_Whatsapp_Config",
                        "Respond_Chats",
                        "Add_Tags",
                        "Create_Tasks",
                        "Create_Tickets"
                    ],
                    "is_active": True
                },
                {
                    "name": "Manager",
                    "description": "Manager can do everything Admin can do except adding/removing Admins or other Managers.",
                    "permissions": [
                        "CRUD_DepartmentHeads",
                        "CRUD_Agents", 
                        "CRUD_Team",
                        "CRUD_Knowledgebase",
                        "Respond_Chats",
                        "Add_Tags",
                        "Create_Tasks",
                        "Create_Tickets"
                    ],
                    "is_active": True
                },
                {
                    "name": "Department Head",
                    "description": "Manages agents and chats within their department. Departments are separated by WABA.",
                    "permissions": [
                        "Add_Agents",
                        "Manage_Chats_Department",
                        "Respond_Chats_Department", 
                        "Add_Tags_Department",
                        "Create_Tasks_Department",
                        "Create_Tickets_Department",
                        "View_All_Agents_Chats"
                    ],
                    "is_active": True
                },
                {
                    "name": "Agent",
                    "description": "Handles chats and tasks either across all departments or a specific department.",
                    "permissions": [
                        "Respond_Chats",
                        "Add_Tags",
                        "Create_Tasks", 
                        "Create_Tickets"
                    ],
                    "is_active": True
                },
                {
                    "name": "Team",
                    "description": "Other employees who can be mentioned in chats, tasks, or tickets.",
                    "permissions": [
                        "Respond_Assigned_Chats",
                        "Respond_Assigned_Tasks",
                        "Respond_Assigned_Tickets"
                    ],
                    "is_active": True
                }
            ]
            
            roles_created = 0
            roles_updated = 0
            
            for role_data in predefined_roles:
                # Check if role already exists
                existing_role = db.query(Role).filter(Role.name == role_data["name"]).first()
                
                if existing_role:
                    # Update existing role if needed
                    if (existing_role.description != role_data["description"] or 
                        existing_role.permissions != role_data["permissions"] or
                        existing_role.is_active != role_data["is_active"]):
                        
                        existing_role.description = role_data["description"]
                        existing_role.permissions = role_data["permissions"]
                        existing_role.is_active = role_data["is_active"]
                        roles_updated += 1
                        app_logger.log_info("role_updated", f"Updated role: {role_data['name']}")
                else:
                    # Create new role
                    new_role = Role(
                        name=role_data["name"],
                        description=role_data["description"],
                        permissions=role_data["permissions"],
                        is_active=role_data["is_active"]
                    )
                    db.add(new_role)
                    roles_created += 1
                    app_logger.log_info("role_created", f"Created new role: {role_data['name']}")
            
            # Commit all changes
            db.commit()
            
            app_logger.log_info("role_seeding_complete", 
                              f"Role seeding completed. Created: {roles_created}, Updated: {roles_updated}")
            
            return True
            
        except Exception as e:
            db.rollback()
            app_logger.log_error("role_seeding_error", f"Error seeding roles: {str(e)}")
            return False
    
    @staticmethod
    def ensure_roles_exist(db: Session) -> bool:
        """Ensure all predefined roles exist in the database"""
        try:
            # Get all existing role names
            existing_roles = db.query(Role.name).all()
            existing_role_names = [role[0] for role in existing_roles]
            
            # Check if all predefined roles exist
            required_roles = ["Admin", "Manager", "Department Head", "Agent", "Team"]
            missing_roles = [role for role in required_roles if role not in existing_role_names]
            
            if missing_roles:
                app_logger.log_info("role_seeding_required", f"Missing roles detected: {missing_roles}")
                return RoleSeedingService.seed_roles(db)
            else:
                app_logger.log_info("role_seeding_skipped", "All predefined roles already exist")
                return True
                
        except Exception as e:
            app_logger.log_error("role_check_error", f"Error checking roles: {str(e)}")
            return False 