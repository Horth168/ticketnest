"""A backup restores into a freshly migrated and seeded database, and never over live data."""
import pytest

from app.database import Base, SessionLocal, engine
from app.models import Artist, PlatformSetting, User
from app.services import backup
from conftest import create_listing
from scripts import restore_backup


def test_backup_restores_over_default_rows_only(client, setup, tmp_path):
    create_listing(client, setup)
    with SessionLocal() as db:
        db.merge(PlatformSetting(key="fees", value={"seller_commission_bps": 1500}))
        db.commit()
        data, counts = backup.dump(db)
    f = tmp_path / "b.json.gz"
    f.write_bytes(data)
    with pytest.raises(SystemExit, match="not empty"):
        restore_backup.main(str(f))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:      # what migrations and seed.py leave in a new database
        db.add(PlatformSetting(key="fees", value={"seller_commission_bps": 1}))
        db.add(Artist(name="Default", slug="default"))
        db.commit()
    restore_backup.main(str(f))
    with SessionLocal() as db:
        assert db.get(PlatformSetting, "fees").value == {"seller_commission_bps": 1500}
        assert db.query(Artist).filter_by(slug="default").first() is None
        assert db.query(User).count() == counts["users"]
        assert backup.dump(db)[1] == counts
