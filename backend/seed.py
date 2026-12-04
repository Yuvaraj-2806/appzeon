import asyncio
from datetime import timedelta

from app.core.config import get_settings
from app.core.database import close_mongo_connection, connect_to_mongo
from app.core.security import hash_password
from app.models import (
    ActivityAction,
    ActivityEntityType,
    ActivityLogDocument,
    CommentDocument,
    ProjectDocument,
    ProjectStatus,
    TaskDocument,
    TaskPriority,
    TaskStatus,
    UserDocument,
    UserRole,
)
from app.utils.object_id import utc_now


async def seed_database() -> None:
    """Populate MongoDB with initial admin, team members, projects, tasks, comments, and logs."""
    settings = get_settings()
    db = await connect_to_mongo()
    now = utc_now()

    try:
        existing_admin = await db["users"].find_one({"email": settings.default_admin_email.lower()})
        if existing_admin is not None:
            print("Seed skipped: default admin already exists.")
            return

        users = [
            UserDocument(
                name=settings.default_admin_name,
                email=settings.default_admin_email,
                password_hash=hash_password(settings.default_admin_password),
                role=UserRole.ADMIN,
                is_active=True,
                created_at=now,
                updated_at=now,
            ),
            UserDocument(
                name=settings.default_pm_name,
                email=settings.default_pm_email,
                password_hash=hash_password(settings.default_pm_password),
                role=UserRole.PROJECT_MANAGER,
                is_active=True,
                created_at=now,
                updated_at=now,
            ),
            UserDocument(
                name="Rohan Kapoor",
                email="rohan.kapoor@appzeon.com",
                password_hash=hash_password(settings.default_pm_password),
                role=UserRole.PROJECT_MANAGER,
                is_active=True,
                created_at=now,
                updated_at=now,
            ),
            UserDocument(
                name=settings.default_dev_name,
                email=settings.default_dev_email,
                password_hash=hash_password(settings.default_dev_password),
                role=UserRole.DEVELOPER,
                is_active=True,
                created_at=now,
                updated_at=now,
            ),
            UserDocument(
                name="Vikram Joshi",
                email="vikram.joshi@appzeon.com",
                password_hash=hash_password(settings.default_dev_password),
                role=UserRole.DEVELOPER,
                is_active=True,
                created_at=now,
                updated_at=now,
            ),
            UserDocument(
                name="Neha Verma",
                email="neha.verma@appzeon.com",
                password_hash=hash_password(settings.default_dev_password),
                role=UserRole.DEVELOPER,
                is_active=True,
                created_at=now,
                updated_at=now,
            ),
        ]

        await db["users"].insert_many([u.model_dump(by_alias=True) for u in users])
        admin, pm_priya, pm_rohan, dev_ananya, dev_vikram, dev_neha = users

        projects = [
            ProjectDocument(
                name="Customer Portal Redesign",
                description="Modernize onboarding flows, billing views, and account settings.",
                status=ProjectStatus.ACTIVE,
                start_date=now - timedelta(days=20),
                end_date=now + timedelta(days=25),
                manager_id=pm_priya.id,
                member_ids=[dev_ananya.id, dev_vikram.id],
                created_by=admin.id,
                created_at=now - timedelta(days=20),
                updated_at=now - timedelta(days=1),
            ),
            ProjectDocument(
                name="Billing Webhook Service",
                description="Reliable invoice event processing and retry queue for payment events.",
                status=ProjectStatus.ACTIVE,
                start_date=now - timedelta(days=15),
                end_date=now + timedelta(days=18),
                manager_id=pm_rohan.id,
                member_ids=[dev_vikram.id, dev_neha.id],
                created_by=admin.id,
                created_at=now - timedelta(days=15),
                updated_at=now - timedelta(days=2),
            ),
            ProjectDocument(
                name="Internal Audit Dashboard",
                description="Role-based activity reporting and export tools for operations.",
                status=ProjectStatus.PLANNING,
                start_date=now + timedelta(days=2),
                end_date=now + timedelta(days=40),
                manager_id=pm_priya.id,
                member_ids=[dev_ananya.id, dev_neha.id],
                created_by=admin.id,
                created_at=now - timedelta(days=3),
                updated_at=now - timedelta(days=3),
            ),
        ]

        await db["projects"].insert_many([p.model_dump(by_alias=True) for p in projects])
        portal_proj, billing_proj, audit_proj = projects

        tasks = [
            TaskDocument(
                title="Fix login redirect bug",
                description="Preserve requested destination path after JWT sign-in completes.",
                project_id=portal_proj.id,
                assigned_to=dev_ananya.id,
                created_by=pm_priya.id,
                priority=TaskPriority.CRITICAL,
                status=TaskStatus.IN_PROGRESS,
                start_date=now - timedelta(days=8),
                due_date=now - timedelta(days=2),
                created_at=now - timedelta(days=8),
                updated_at=now - timedelta(days=1),
            ),
            TaskDocument(
                title="Design project list page",
                description="Implement searchable project cards and status filters.",
                project_id=portal_proj.id,
                assigned_to=dev_vikram.id,
                created_by=pm_priya.id,
                priority=TaskPriority.HIGH,
                status=TaskStatus.IN_REVIEW,
                start_date=now - timedelta(days=10),
                due_date=now + timedelta(days=3),
                created_at=now - timedelta(days=10),
                updated_at=now - timedelta(hours=6),
            ),
            TaskDocument(
                title="Set up profile password form",
                description="Add client validation and backend error banners on password update.",
                project_id=portal_proj.id,
                assigned_to=dev_ananya.id,
                created_by=pm_priya.id,
                priority=TaskPriority.MEDIUM,
                status=TaskStatus.COMPLETED,
                start_date=now - timedelta(days=14),
                due_date=now - timedelta(days=5),
                created_at=now - timedelta(days=14),
                updated_at=now - timedelta(days=5),
            ),
            TaskDocument(
                title="Verify Stripe signature header",
                description="Reject webhook payloads when HMAC signature verification fails.",
                project_id=billing_proj.id,
                assigned_to=dev_neha.id,
                created_by=pm_rohan.id,
                priority=TaskPriority.CRITICAL,
                status=TaskStatus.PENDING,
                start_date=now - timedelta(days=6),
                due_date=now - timedelta(days=1),
                created_at=now - timedelta(days=6),
                updated_at=now - timedelta(days=6),
            ),
            TaskDocument(
                title="Implement exponential backoff worker",
                description="Retry failed invoice notifications up to five attempts.",
                project_id=billing_proj.id,
                assigned_to=dev_vikram.id,
                created_by=pm_rohan.id,
                priority=TaskPriority.HIGH,
                status=TaskStatus.IN_PROGRESS,
                start_date=now - timedelta(days=4),
                due_date=now + timedelta(days=6),
                created_at=now - timedelta(days=4),
                updated_at=now - timedelta(days=1),
            ),
            TaskDocument(
                title="Document webhook error codes",
                description="Add status codes and payload examples to API documentation.",
                project_id=billing_proj.id,
                assigned_to=dev_neha.id,
                created_by=pm_rohan.id,
                priority=TaskPriority.LOW,
                status=TaskStatus.COMPLETED,
                start_date=now - timedelta(days=9),
                due_date=now - timedelta(days=3),
                created_at=now - timedelta(days=9),
                updated_at=now - timedelta(days=3),
            ),
            TaskDocument(
                title="Define audit export CSV columns",
                description="Align column names with compliance team requirements.",
                project_id=audit_proj.id,
                assigned_to=dev_ananya.id,
                created_by=pm_priya.id,
                priority=TaskPriority.LOW,
                status=TaskStatus.PENDING,
                start_date=now,
                due_date=now + timedelta(days=10),
                created_at=now,
                updated_at=now,
            ),
        ]

        await db["tasks"].insert_many([t.model_dump(by_alias=True) for t in tasks])
        login_bug, design_list, _, webhook_sig, backoff_task, _, _ = tasks

        comments = [
            CommentDocument(
                task_id=login_bug.id,
                project_id=portal_proj.id,
                author_id=dev_ananya.id,
                content="Reproduced the issue when token refresh runs during route transition.",
                created_at=now - timedelta(days=2),
                updated_at=now - timedelta(days=2),
            ),
            CommentDocument(
                task_id=login_bug.id,
                project_id=portal_proj.id,
                author_id=pm_priya.id,
                content="Please prioritize this today so QA can verify the login flow.",
                created_at=now - timedelta(days=1),
                updated_at=now - timedelta(days=1),
            ),
            CommentDocument(
                task_id=design_list.id,
                project_id=portal_proj.id,
                author_id=dev_vikram.id,
                content="Submitted for review with responsive table and mobile card layout.",
                created_at=now - timedelta(hours=6),
                updated_at=now - timedelta(hours=6),
            ),
        ]
        await db["comments"].insert_many([c.model_dump(by_alias=True) for c in comments])

        logs = [
            ActivityLogDocument(
                entity_type=ActivityEntityType.PROJECT,
                entity_id=portal_proj.id,
                project_id=portal_proj.id,
                actor_id=admin.id,
                action=ActivityAction.PROJECT_CREATED,
                details={"name": portal_proj.name},
                created_at=now - timedelta(days=20),
            ),
            ActivityLogDocument(
                entity_type=ActivityEntityType.TASK,
                entity_id=login_bug.id,
                project_id=portal_proj.id,
                task_id=login_bug.id,
                actor_id=pm_priya.id,
                action=ActivityAction.TASK_CREATED,
                details={"title": login_bug.title},
                created_at=now - timedelta(days=8),
            ),
            ActivityLogDocument(
                entity_type=ActivityEntityType.TASK,
                entity_id=login_bug.id,
                project_id=portal_proj.id,
                task_id=login_bug.id,
                actor_id=dev_ananya.id,
                action=ActivityAction.STATUS_CHANGED,
                details={"from": TaskStatus.PENDING.value, "to": TaskStatus.IN_PROGRESS.value},
                created_at=now - timedelta(days=2),
            ),
            ActivityLogDocument(
                entity_type=ActivityEntityType.TASK,
                entity_id=design_list.id,
                project_id=portal_proj.id,
                task_id=design_list.id,
                actor_id=dev_vikram.id,
                action=ActivityAction.STATUS_CHANGED,
                details={"from": TaskStatus.IN_PROGRESS.value, "to": TaskStatus.IN_REVIEW.value},
                created_at=now - timedelta(hours=6),
            ),
            ActivityLogDocument(
                entity_type=ActivityEntityType.TASK,
                entity_id=webhook_sig.id,
                project_id=billing_proj.id,
                task_id=webhook_sig.id,
                actor_id=pm_rohan.id,
                action=ActivityAction.ASSIGNMENT_CHANGED,
                details={"assigned_to": dev_neha.email},
                created_at=now - timedelta(days=6),
            ),
            ActivityLogDocument(
                entity_type=ActivityEntityType.TASK,
                entity_id=backoff_task.id,
                project_id=billing_proj.id,
                task_id=backoff_task.id,
                actor_id=pm_rohan.id,
                action=ActivityAction.TASK_CREATED,
                details={"title": backoff_task.title},
                created_at=now - timedelta(days=4),
            ),
        ]
        await db["activity_logs"].insert_many([log.model_dump(by_alias=True) for log in logs])

        print(
            f"Seeded {len(users)} users, {len(projects)} projects, "
            f"{len(tasks)} tasks, {len(comments)} comments, {len(logs)} activity logs."
        )
    finally:
        await close_mongo_connection()


if __name__ == "__main__":
    asyncio.run(seed_database())
