"""路由层：只做参数校验与响应封装，业务逻辑全部下沉到 services。"""
from fastapi import APIRouter, HTTPException, Query

from ..schemas import AnswerItem, CheckinRequest, NoteCreate, QARequest, QuizSubmit
from ..services import knowledge_service as ks
from ..services import quiz_service as qs
from ..services import term_service as ts
from ..services import user_service as us

router = APIRouter()


# ---------- 节气内容 ----------
@router.get("/terms", tags=["节气内容"], summary="节气列表（可含详情）")
def list_terms(detail: bool = Query(False, description="是否返回三候/气候等详情")):
    return {"total": 24, "items": [ts.detail(t["id"]) if detail else t
                                   for t in ts.all_terms()]}


@router.get("/terms/today", tags=["节气内容"], summary="今日节气与倒计时")
def today():
    return ts.today_term()


@router.get("/terms/{term_id}", tags=["节气内容"], summary="节气详情（含跨模态关联）")
def term_detail(term_id: int):
    data = ts.detail(term_id)
    if not data:
        raise HTTPException(status_code=404, detail="节气不存在")
    return data


# ---------- 知识可视化 ----------
@router.get("/graph", tags=["知识可视化"], summary="全局知识星图数据")
def graph():
    return ts.star_graph()


@router.get("/stats/overview", tags=["知识可视化"], summary="平台数据总览与气候序列")
def stats():
    return ts.overview_stats()


# ---------- 知识服务 ----------
@router.get("/search", tags=["知识服务"], summary="跨模态全文检索")
def search(q: str = Query("", description="关键词")):
    return ks.search(q)


@router.post("/qa", tags=["知识服务"], summary="节气知识问答")
def qa(payload: QARequest):
    return ks.ask(payload.question, payload.uid)


@router.get("/recommend", tags=["知识服务"], summary="个性化内容推荐")
def recommend(uid: str = Query("", description="用户标识")):
    return ks.recommend(uid)


# ---------- 出版游戏化 ----------
@router.post("/quiz/start", tags=["出版游戏化"], summary="开始一轮闯关（5 题）")
def quiz_start(size: int = Query(5, ge=1, le=10), termId: int | None = None):
    return qs.start(size=size, term_id=termId)


@router.post("/quiz/submit", tags=["出版游戏化"], summary="提交答案并结算积分/印章")
def quiz_submit(payload: QuizSubmit):
    return qs.submit(payload.uid, [a.model_dump() for a in payload.answers])


# ---------- 个人中心 ----------
@router.post("/users/profile", tags=["个人中心"], summary="获取/初始化个人档案")
def profile(payload: dict):
    return us.profile(payload.get("uid", "guest"), payload.get("nickname", "访客"))


@router.get("/users/{uid}/profile", tags=["个人中心"], summary="查询个人档案与印章墙")
def get_profile(uid: str):
    return us.profile(uid)


@router.post("/users/checkin", tags=["个人中心"], summary="每日打卡")
def checkin(payload: CheckinRequest):
    return us.checkin(payload.uid)


@router.get("/users/{uid}/notes", tags=["个人中心"], summary="阅读笔记列表")
def notes(uid: str):
    return {"items": us.notes(uid)}


@router.post("/users/notes", tags=["个人中心"], summary="新增阅读笔记")
def add_note(payload: NoteCreate):
    return us.add_note(payload.uid, payload.termId, payload.content)
