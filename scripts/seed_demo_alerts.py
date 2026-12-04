import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import AlertRow, DeviceRow


DEMO_ALERTS = (
    ("RTR-106", "[DEMO-H7] Demo 01: simulated interface interruption."),
    ("RTR-106", "[DEMO-H7] Demo 02: simulated recovery verification."),
    ("SW-102", "[DEMO-H7] Demo 03: simulated switch port warning."),
    ("App-Server-01", "[DEMO-H7] Demo 04: simulated reachability warning."),
)
DEMO_PREFIX = "[DEMO-H7]"


def seed_demo_alerts() -> tuple[list[int], int]:
    inserted_ids: list[int] = []
    skipped = 0
    now = datetime.now(timezone.utc)

    with SessionLocal() as session:
        for index, (device_id, message) in enumerate(DEMO_ALERTS):
            if session.get(DeviceRow, device_id) is None:
                raise ValueError(f"Demo device does not exist: {device_id}")
            existing_id = session.scalar(
                select(AlertRow.id).where(
                    AlertRow.device_id == device_id,
                    AlertRow.message == message,
                )
            )
            if existing_id is not None:
                skipped += 1
                continue

            row = AlertRow(
                device_id=device_id,
                message=message,
                timestamp=now - timedelta(minutes=len(DEMO_ALERTS) - index),
            )
            session.add(row)
            session.flush()
            inserted_ids.append(row.id)

        session.commit()

    return inserted_ids, skipped


def cleanup_demo_alerts() -> int:
    with SessionLocal() as session:
        demo_rows = session.scalars(
            select(AlertRow).where(AlertRow.message.startswith(f"{DEMO_PREFIX} "))
        ).all()
        removed = len(demo_rows)
        for row in demo_rows:
            session.delete(row)
        session.commit()
    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or remove only NetPulse Hands-on 7 demo alerts.")
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Remove only alerts whose message begins with the [DEMO-H7] marker.",
    )
    args = parser.parse_args()

    if args.cleanup:
        print(f"Removed demo alerts: {cleanup_demo_alerts()}")
        return

    inserted_ids, skipped = seed_demo_alerts()
    print(f"Inserted demo alert IDs: {inserted_ids}")
    print(f"Inserted: {len(inserted_ids)}")
    print(f"Skipped: {skipped}")


if __name__ == "__main__":
    main()
