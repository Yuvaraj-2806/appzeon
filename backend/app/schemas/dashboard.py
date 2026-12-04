from datetime import datetime

from pydantic import BaseModel

from app.models.enums import TaskPriority, TaskStatus


class ChartCountItem(BaseModel):
    name: str
    count: int


class DeveloperWorkloadItem(BaseModel):
    developer_id: str
    name: str
    count: int


class ProjectWorkloadItem(BaseModel):
    project_id: str
    name: str
    count: int


class UpcomingDeadlineItem(BaseModel):
    id: str
    title: str
    project_id: str
    project_name: str
    priority: TaskPriority
    status: TaskStatus
    due_date: datetime
    is_overdue: bool


class DashboardBase(BaseModel):
    total_projects: int
    total_tasks: int
    pending: int
    in_progress: int
    in_review: int
    completed: int
    overdue: int
    completion_percentage: float
    tasks_by_status: list[ChartCountItem]
    tasks_by_priority: list[ChartCountItem]


class AdminDashboardResponse(DashboardBase):
    tasks_per_developer: list[DeveloperWorkloadItem]
    tasks_per_project: list[ProjectWorkloadItem]


class ManagerDashboardResponse(DashboardBase):
    tasks_per_developer: list[DeveloperWorkloadItem]


class DeveloperDashboardResponse(DashboardBase):
    upcoming_deadlines: list[UpcomingDeadlineItem]
