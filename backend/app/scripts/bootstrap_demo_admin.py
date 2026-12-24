
"""Create the initial demo hospital administrator."""

import asyncio
from getpass import getpass

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.user import User, Role, Organization
from app.models.organization_membership import OrganizationMembership
from app.security.password import hash_password


ADMIN_EMAIL = "hospital.admin@healthcare-demo.org"
ADMIN_NAME = "Demo Hospital Admin"
HOSPITAL_SLUG = "healthcare-demo"


async def bootstrap_admin():
    password = getpass("Enter password for demo hospital admin: ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        raise ValueError("Passwords do not match.")

    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    async with AsyncSessionLocal() as db:

        hospital_result = await db.execute(
            select(Organization).where(
                Organization.slug == HOSPITAL_SLUG,
                Organization.is_active.is_(True),
            )
        )

        hospital = hospital_result.scalar_one_or_none()

        if hospital is None:
            raise RuntimeError("Active demo hospital was not found.")

        existing_result = await db.execute(
            select(User).where(User.email == ADMIN_EMAIL)
        )

        existing_user = existing_result.scalar_one_or_none()

        if existing_user is not None:
            raise RuntimeError(
                f"Account {ADMIN_EMAIL} already exists. "
                "No existing account was modified."
            )

        admin = User(
            email=ADMIN_EMAIL,
            full_name=ADMIN_NAME,
            hashed_password=hash_password(password),
            role=Role.HOSPITAL_ADMIN,
            organization_id=hospital.id,
            is_active=True,
            is_verified=True,
        )

        db.add(admin)
        await db.flush()

        membership = OrganizationMembership(
            organization_id=hospital.id,
            user_id=admin.id,
            role="hospital_admin",
            is_active=True,
        )

        db.add(membership)

        await db.commit()

        print("\nDemo hospital administrator created successfully.")
        print(f"Email: {ADMIN_EMAIL}")
        print(f"Hospital: {hospital.name}")
        print(f"User ID: {admin.id}")
        print(f"Membership ID: {membership.id}")


if __name__ == "__main__":
    asyncio.run(bootstrap_admin())

