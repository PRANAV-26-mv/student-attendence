import argparse
import asyncio
import json
import os
import sys

from app.core.database import AsyncSessionLocal, init_db
from app.services.provisioning import provision_admin, seed_demo_data


async def _run_provision_admin(email: str, password: str, name: str) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        user = await provision_admin(db, email=email, password=password, full_name=name)
        print(json.dumps({"status": "ok", "admin_id": user.id, "email": user.email}))


async def _run_seed_demo(
    faculty_email: str,
    faculty_password: str | None,
    student_email: str,
    student_password: str | None,
) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        res = await seed_demo_data(
            db,
            faculty_email=faculty_email,
            faculty_password=faculty_password,
            student_email=student_email,
            student_password=student_password,
        )
        print(json.dumps(res, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="SCIP Management CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_admin = sub.add_parser("provision-admin", help="Provision an initial administrator account")
    p_admin.add_argument("--email", default=os.getenv("SCIP_INITIAL_ADMIN_EMAIL", ""))
    p_admin.add_argument("--password", default=os.getenv("SCIP_INITIAL_ADMIN_PASSWORD", ""))
    p_admin.add_argument("--name", default=os.getenv("SCIP_INITIAL_ADMIN_NAME", "SCIP Platform Administrator"))

    p_demo = sub.add_parser("seed-demo", help="Seed labeled demonstration campus data (is_demo_data=True)")
    p_demo.add_argument("--faculty-email", default="dr.elena.vance@scip.demo.edu")
    p_demo.add_argument("--faculty-password", default=None)
    p_demo.add_argument("--student-email", default="maya.lin@scip.demo.edu")
    p_demo.add_argument("--student-password", default=None)

    args = parser.parse_args()
    if args.command == "provision-admin":
        if not args.email or not args.password:
            print("Error: --email and --password (or SCIP_INITIAL_ADMIN_EMAIL / SCIP_INITIAL_ADMIN_PASSWORD) are required.", file=sys.stderr)
            sys.exit(1)
        asyncio.run(_run_provision_admin(args.email, args.password, args.name))
    elif args.command == "seed-demo":
        asyncio.run(
            _run_seed_demo(
                args.faculty_email,
                args.faculty_password,
                args.student_email,
                args.student_password,
            )
        )


if __name__ == "__main__":
    main()
