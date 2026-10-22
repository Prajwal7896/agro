
from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from backend.social.routes.feed import router as feed_router
from backend.social.routes.comments import router as comments_router
from backend.social.routes.groups import router as groups_router
from backend.social.routes.posts import router as post_router
from backend.social.routes.profiles import router as profiles_router
from backend.social.routes.reels import router as reels_router
from backend.social.routes.search import router as search_router
from backend.social.routes.stories import router as stories_router
from backend.social.routes.videos import router as videos_router
from backend.social.routes.saved import router as saved_router
from backend.social.routes.notifications import router as notifications_router

router = APIRouter()

@router.get("/social", include_in_schema=False)
def social_home():
    return RedirectResponse(url="/social/home.html", status_code=302)

router.include_router(feed_router)
router.include_router(comments_router)
router.include_router(groups_router)
router.include_router(post_router)
router.include_router(profiles_router)
router.include_router(notifications_router)
router.include_router(reels_router)
router.include_router(search_router)
router.include_router(stories_router)
router.include_router(videos_router)
router.include_router(saved_router)