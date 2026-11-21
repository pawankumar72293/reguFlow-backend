
import re

from sqlalchemy.exc import IntegrityError

from app.repositories.organization_repository import OrganizationRepository


class OrganizationService:

    def __init__(self, db):
        self.repository = OrganizationRepository(db)

    def _generate_slug(self, name: str) -> str:
        base_slug = re.sub(
            r"[^a-z0-9]+",
            "-",
            name.lower(),
        ).strip("-")

        if not base_slug:
            raise ValueError("Organization name must contain letters or numbers")

        slug = base_slug
        counter = 1

        while self.repository.slug_exists(slug):
            counter += 1
            slug = f"{base_slug}-{counter}"

        return slug

    def create_organization(self, data, user_id: int):
        name = data.name.strip()

        if len(name) < 2:
            raise ValueError("Organization name is too short")

        organization_data = {
            "name": name,
            "slug": self._generate_slug(name),
            "industry": data.industry,
            "country": data.country,
        }

        try:
            return self.repository.create_with_owner(
                organization_data,
                user_id,
            )
        except IntegrityError:
            self.repository.db.rollback()
            raise ValueError(
                "Could not create organization. Please try again."
            )

    def get_my_organizations(self, user_id: int):
        return self.repository.get_all_for_user(user_id)

    def get_organization(self, organization_id: int, user_id: int):
        organization = self.repository.get_for_user(
            organization_id,
            user_id,
        )

        if not organization:
            raise ValueError("Organization not found")

        return organization

    def update_organization(
        self,
        organization_id: int,
        user_id: int,
        data: dict,
    ):
        organization = self.get_organization(
            organization_id,
            user_id,
        )

        role = self.repository.get_user_role(
            organization_id,
            user_id,
        )

        if role not in ("owner", "admin"):
            raise PermissionError(
                "Only organization owners and admins can update this organization"
            )
        
        if not data:
            raise ValueError("No update data provided")

        return self.repository.update(organization, data)
