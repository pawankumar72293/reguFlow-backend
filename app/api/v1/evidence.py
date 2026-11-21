
import hashlib
import uuid

from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Query,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User

from app.repositories.organization_repository import OrganizationRepository
from app.repositories.control_test_repository import ControlTestRepository
from app.repositories.evidence_repository import EvidenceRepository


router = APIRouter(
    prefix="/evidence",
    tags=["Evidence Management"]
)

STORAGE_DIR = (
    Path(__file__).resolve().parents[3]
    / "storage"
    / "evidence"
)

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
}


def verify_org(db, organization_id, user_id):

    organization = OrganizationRepository(db).get_for_user(
        organization_id,
        user_id
    )

    if not organization:
        raise HTTPException(404, "Organization not found")


@router.post("/upload/{test_id}")
async def upload_evidence(
    test_id: int,
    organization_id: int = Query(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    test = ControlTestRepository(db).get_by_id(
        test_id,
        organization_id
    )

    if not test:
        raise HTTPException(404, "Control test not found")

    if test.test_result == "pending":
        raise HTTPException(
            400,
            "Submit the control test result before uploading evidence"
        )

    original_name = Path(file.filename or "").name

    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Unsupported file format")

    content_type = ALLOWED_EXTENSIONS[extension]

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    storage_key = f"{uuid.uuid4().hex}{extension}"
    file_path = STORAGE_DIR / storage_key

    digest = hashlib.sha256()
    total_size = 0

    try:
        with file_path.open("wb") as destination:

            while True:

                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        413,
                        "Maximum file size is 10 MB"
                    )

                digest.update(chunk)
                destination.write(chunk)

        if total_size == 0:
            raise HTTPException(400, "Empty files are not allowed")

        repository = EvidenceRepository(db)

        evidence = repository.create({
            "organization_id": organization_id,
            "control_test_id": test_id,
            "uploaded_by": current_user.id,
            "original_filename": original_name[:255],
            "storage_key": storage_key,
            "content_type": content_type,
            "file_size": total_size,
            "sha256_hash": digest.hexdigest(),
            "verification_status": "pending"
        })

        return {
            "message": "Evidence uploaded successfully",
            "evidence_id": evidence.id,
            "filename": evidence.original_filename,
            "verification_status": evidence.verification_status
        }

    except Exception:
        if file_path.exists():
            file_path.unlink()
        raise

    finally:
        await file.close()


@router.get("/test/{test_id}")
def list_evidence(
    test_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    test = ControlTestRepository(db).get_by_id(
        test_id, organization_id
    )

    if not test:
        raise HTTPException(404, "Control test not found")

    records = EvidenceRepository(db).get_by_test(
        test_id, organization_id
    )

    return {
        "total": len(records),
        "evidence": [
            {
                "id": item.id,
                "filename": item.original_filename,
                "file_size": item.file_size,
                "verification_status": item.verification_status,
                "created_at": item.created_at
            }
            for item in records
        ]
    }


@router.get("/{evidence_id}/download")
def download_evidence(
    evidence_id: int,
    organization_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    verify_org(db, organization_id, current_user.id)

    evidence = EvidenceRepository(db).get_by_id(
        evidence_id, organization_id
    )

    if not evidence:
        raise HTTPException(404, "Evidence not found")

    file_path = STORAGE_DIR / evidence.storage_key

    if not file_path.is_file():
        raise HTTPException(404, "Stored file not found")

    return FileResponse(
        path=file_path,
        filename=evidence.original_filename,
        media_type=evidence.content_type
    )
