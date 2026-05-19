from backend.routers.meetings import router as meetings_router
from backend.routers.tasks import router as tasks_router
from backend.routers.blockers import router as blockers_router
from backend.routers.followups import router as followups_router
from backend.routers.scheduler import router as scheduler_router
from backend.routers.memory import router as memory_router
from backend.routers.graph import router as graph_router
from backend.routers.chat import router as chat_router
from backend.routers.planner import router as planner_router
from backend.routers.calendar import router as calendar_router
from backend.routers.teams import router as teams_router

__all__ = [
    "meetings_router",
    "tasks_router",
    "blockers_router",
    "followups_router",
    "scheduler_router",
    "memory_router",
    "graph_router",
    "chat_router",
    "planner_router",
    "calendar_router",
    "teams_router",
]
