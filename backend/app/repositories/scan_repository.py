from sqlalchemy.orm import Session

from app.models.scan import Scan


class ScanRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, scan_id: str) -> Scan | None:
        return self.db.get(Scan, scan_id)

    def list_by_user(self, user_id: str, limit: int = 20, offset: int = 0) -> list[Scan]:
        return (
            self.db.query(Scan)
            .filter(Scan.user_id == user_id)
            .order_by(Scan.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def create(self, user_id: str, input_type: str, barcode: str | None = None) -> Scan:
        scan = Scan(user_id=user_id, input_type=input_type, barcode=barcode)
        self.db.add(scan)
        self.db.commit()
        self.db.refresh(scan)
        return scan
