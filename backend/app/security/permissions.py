"""Role-based permissions system."""

from enum import Enum
from typing import ClassVar

from app.models.user import Role


class Permission(str, Enum):
    """System permissions."""

    # User management
    USER_CREATE = "user:create"
    USER_READ = "user:read"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"
    USER_LIST = "user:list"

    # Conversation management
    CONVERSATION_CREATE = "conversation:create"
    CONVERSATION_READ = "conversation:read"
    CONVERSATION_UPDATE = "conversation:update"
    CONVERSATION_DELETE = "conversation:delete"
    CONVERSATION_LIST = "conversation:list"

    # Message management
    MESSAGE_CREATE = "message:create"
    MESSAGE_READ = "message:read"
    MESSAGE_LIST = "message:list"

    # Document management
    DOCUMENT_UPLOAD = "document:upload"
    DOCUMENT_READ = "document:read"
    DOCUMENT_UPDATE = "document:update"
    DOCUMENT_DELETE = "document:delete"
    DOCUMENT_LIST = "document:list"
    DOCUMENT_PROCESS = "document:process"

    # Agent/Chat
    CHAT = "chat"
    CHAT_STREAM = "chat:stream"

    # Admin
    ADMIN_USERS = "admin:users"
    ADMIN_ORGANIZATIONS = "admin:organizations"
    ADMIN_AUDIT_LOGS = "admin:audit_logs"
    ADMIN_SYSTEM = "admin:system"

    # Clinical (doctor-specific)
    CLINICAL_NOTES_READ = "clinical:notes:read"
    CLINICAL_NOTES_WRITE = "clinical:notes:write"
    PATIENT_RECORDS_READ = "patient:records:read"
    PATIENT_RECORDS_WRITE = "patient:records:write"

    # Hospital admin
    HOSPITAL_STAFF_MANAGE = "hospital:staff:manage"
    HOSPITAL_REPORTS = "hospital:reports"
    HOSPITAL_SETTINGS = "hospital:settings"


class RolePermissions:
    """Maps roles to their permissions."""

    _ROLE_PERMISSIONS: ClassVar[dict[Role, set[Permission]]] = {
        Role.PATIENT: {
            Permission.USER_READ,
            Permission.USER_UPDATE,  # own profile
            Permission.CONVERSATION_CREATE,
            Permission.CONVERSATION_READ,
            Permission.CONVERSATION_UPDATE,
            Permission.CONVERSATION_DELETE,
            Permission.CONVERSATION_LIST,
            Permission.MESSAGE_CREATE,
            Permission.MESSAGE_READ,
            Permission.MESSAGE_LIST,
            Permission.DOCUMENT_UPLOAD,
            Permission.DOCUMENT_READ,
            Permission.DOCUMENT_LIST,
            Permission.CHAT,
            Permission.CHAT_STREAM,
        },
        Role.DOCTOR: {
            Permission.USER_READ,
            Permission.USER_UPDATE,
            Permission.CONVERSATION_CREATE,
            Permission.CONVERSATION_READ,
            Permission.CONVERSATION_UPDATE,
            Permission.CONVERSATION_DELETE,
            Permission.CONVERSATION_LIST,
            Permission.MESSAGE_CREATE,
            Permission.MESSAGE_READ,
            Permission.MESSAGE_LIST,
            Permission.DOCUMENT_UPLOAD,
            Permission.DOCUMENT_READ,
            Permission.DOCUMENT_UPDATE,
            Permission.DOCUMENT_DELETE,
            Permission.DOCUMENT_LIST,
            Permission.DOCUMENT_PROCESS,
            Permission.CHAT,
            Permission.CHAT_STREAM,
            Permission.CLINICAL_NOTES_READ,
            Permission.CLINICAL_NOTES_WRITE,
            Permission.PATIENT_RECORDS_READ,
            Permission.PATIENT_RECORDS_WRITE,
        },
        Role.HOSPITAL_ADMIN: {
            Permission.USER_READ,
            Permission.USER_UPDATE,
            Permission.USER_LIST,
            Permission.CONVERSATION_CREATE,
            Permission.CONVERSATION_READ,
            Permission.CONVERSATION_UPDATE,
            Permission.CONVERSATION_DELETE,
            Permission.CONVERSATION_LIST,
            Permission.MESSAGE_CREATE,
            Permission.MESSAGE_READ,
            Permission.MESSAGE_LIST,
            Permission.DOCUMENT_UPLOAD,
            Permission.DOCUMENT_READ,
            Permission.DOCUMENT_UPDATE,
            Permission.DOCUMENT_DELETE,
            Permission.DOCUMENT_LIST,
            Permission.DOCUMENT_PROCESS,
            Permission.CHAT,
            Permission.CHAT_STREAM,
            Permission.ADMIN_USERS,
            Permission.ADMIN_AUDIT_LOGS,
            Permission.HOSPITAL_STAFF_MANAGE,
            Permission.HOSPITAL_REPORTS,
            Permission.HOSPITAL_SETTINGS,
        },
        Role.SYSTEM_ADMIN: {
            # System admin has all permissions
            perm for perm in Permission
        },
    }

    @classmethod
    def get_permissions(cls, role: Role) -> set[Permission]:
        """Get all permissions for a role."""
        return cls._ROLE_PERMISSIONS.get(role, set())

    @classmethod
    def has_permission(cls, role: Role, permission: Permission) -> bool:
        """Check if a role has a specific permission."""
        return permission in cls.get_permissions(role)

    @classmethod
    def get_role_hierarchy(cls) -> list[Role]:
        """Get roles ordered by privilege (lowest to highest)."""
        return [Role.PATIENT, Role.DOCTOR, Role.HOSPITAL_ADMIN, Role.SYSTEM_ADMIN]

    @classmethod
    def can_manage_role(cls, manager_role: Role, target_role: Role) -> bool:
        """Check if a role can manage another role."""
        hierarchy = cls.get_role_hierarchy()
        try:
            manager_idx = hierarchy.index(manager_role)
            target_idx = hierarchy.index(target_role)
            return manager_idx > target_idx
        except ValueError:
            return False