from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.modules.research_agent.analyst import AIResearchAnalyst, ResearchQueryRequest, ResearchResponse

router = APIRouter(prefix="/research", tags=["AI Research Analyst"])

@router.post("/ask", response_model=ResearchResponse)
async def ask_research_analyst(payload: ResearchQueryRequest, db: AsyncSession = Depends(get_db)):
    try:
        analyst = AIResearchAnalyst(db)
        return await analyst.answer_query(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Research agent error: {str(e)}")

