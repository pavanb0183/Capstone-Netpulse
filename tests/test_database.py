import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService


@pytest.fixture
def db_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
        session.rollback()
    engine.dispose()


def make_device(device_id="RTR-101", status="online"):
    return DeviceCreate(
        device_id=device_id,
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
        status=status,
    )


def test_database_create_read_update_summary_and_duplicate(db_session):
    service = DeviceService(SQLAlchemyDeviceRepository(db_session))
    registered = service.register(make_device())
    db_session.commit()

    assert service.get("RTR-101") == registered
    assert service.update_status("RTR-101", "offline").status == "offline"
    db_session.commit()
    assert service.get_device_summary().offline_count == 1

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_database_missing_and_online_offline_alert_once(db_session):
    service = DeviceService(SQLAlchemyDeviceRepository(db_session))
    service.register(make_device())
    db_session.commit()

    with pytest.raises(DeviceNotFoundError):
        service.get("missing")

    service.update_status("RTR-101", "offline")
    service.update_status("RTR-101", "offline")
    db_session.commit()
    assert len(service._repository.list_alerts()) == 1


def test_persistence_across_sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'persist.db'}")
    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as first:
        service = DeviceService(SQLAlchemyDeviceRepository(first))
        service.register(make_device())
        first.commit()

    with Session(engine, expire_on_commit=False) as second:
        service = DeviceService(SQLAlchemyDeviceRepository(second))
        assert service.get("RTR-101").device_id == "RTR-101"

    engine.dispose()


def test_status_and_alert_roll_back_together(db_session):
    service = DeviceService(SQLAlchemyDeviceRepository(db_session))
    service.register(make_device())
    db_session.commit()

    service.update_status("RTR-101", "offline")
    db_session.flush()
    db_session.rollback()

    saved = db_session.get(DeviceRow, "RTR-101")
    alert_count = db_session.query(AlertRow).count()
    assert saved.status == "online"
    assert alert_count == 0
