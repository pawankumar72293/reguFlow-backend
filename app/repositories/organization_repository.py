
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import Organization, OrganizationMember


class OrganizationRepository:

    def __init__(self, db: Session):
        self.db = db

    def slug_exists(self, slug: str) -> bool:
        statement = select(Organization.id).where(
            Organization.slug == slug
        )
        return self.db.scalar(statement) is not None

    def create_with_owner(
        self,
        organization_data: dict,
        user_id: int,
    ):
        organization = Organization(
            **organization_data,
            created_by_user_id=user_id,
        )

        self.db.add(organization)
        self.db.flush()

        owner = OrganizationMember(
            organization_id=organization.id,
            user_id=user_id,
            role="owner",
            status="active",
        )

        self.db.add(owner)
        self.db.commit()
        self.db.refresh(organization)

        return organization

    def get_all_for_user(self, user_id: int):
        statement = (
            select(Organization)
            .join(
                OrganizationMember,
                OrganizationMember.organization_id == Organization.id,
            )
            .where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.status == "active",
            )
            .order_by(Organization.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def get_for_user(self, organization_id: int, user_id: int):
        statement = (
            select(Organization)
            .join(
                OrganizationMember,
                OrganizationMember.organization_id == Organization.id,
            )
            .where(
                Organization.id == organization_id,
                OrganizationMember.user_id == user_id,
                OrganizationMember.status == "active",
            )
        )

        return self.db.scalar(statement)

    def update(self, organization: Organization, data: dict):
        for key, value in data.items():
            setattr(organization, key, value)

        self.db.commit()
        self.db.refresh(organization)

        return organization

    def get_user_role(self, organization_id: int, user_id: int):
        statement = select(OrganizationMember.role).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user_id,
            OrganizationMember.status == "active",
        )
        return self.db.scalar(statement)