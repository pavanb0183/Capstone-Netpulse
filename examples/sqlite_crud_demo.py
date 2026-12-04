from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory() as directory:
        database = Path(directory) / "crud.db"
        engine = create_engine(f"sqlite:///{database}")
        Base.metadata.create_all(engine)

        with Session(engine, expire_on_commit=False) as session:
            row = DeviceRow(
                device_id="RTR-301",
                name="CRUD Router",
                device_type="router",
                ip_address="192.168.30.1",
                status="online",
            )
            session.add(row)
            session.commit()
            print("Create: added RTR-301")

            found = session.get(DeviceRow, "RTR-301")
            print("Read:", found.device_id, found.status)

            found.status = "offline"
            session.commit()
            print("Update: RTR-301 is offline")

            session.delete(found)
            session.commit()
            print("Delete: removed RTR-301 from temporary database")

        engine.dispose()


if __name__ == "__main__":
    main()
