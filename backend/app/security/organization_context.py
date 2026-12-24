
"""Hospital-scoped authorization dependencies."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User, Organization
from app.models.organization_membership import OrganizationMembership
from app.security.auth import get_current_active_user


@dataclass(frozen=True)
class OrganizationContext:
    """Validated hospital context for the authenticated user."""

    organization_id: UUID
    membership_id: UUID
    role: str


async def get_current_organization(
    organization_id: Annotated[
        UUID,
        Header(alias="X-Organization-ID"),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_active_user),
    ],
    db: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
) -> OrganizationContext:
    """Validate the user's active membership in the requested hospital."""

    statement = (
        select(OrganizationMembership)
        .join(
            Organization,
            Organization.id == OrganizationMembership.organization_id,
        )
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == current_user.id,
            OrganizationMembership.is_active.is_(True),
            Organization.is_active.is_(True),
        )
    )

    result = await db.execute(statement)
    membership = result.scalar_one_or_none()

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have an active membership in this hospital.",
        )

    return OrganizationContext(
        organization_id=membership.organization_id,
        membership_id=membership.id,
        role=membership.role,
    )


def require_organization_roles(*allowed_roles: str):
    """Require a role assigned within the selected hospital."""

    async def role_checker(
        organization: Annotated[
            OrganizationContext,
            Depends(get_current_organization),
        ],
    ) -> OrganizationContext:

        if organization.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "message": "Insufficient hospital permissions.",
                    "required_roles": list(allowed_roles),
                    "current_role": organization.role,
                },
            )

        return organization

    return role_checker
