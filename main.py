from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
import os
import uuid

app = FastAPI()

# 모든 앱에서 접근 허용
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
}


@app.get("/")
def root():
    return {"status": "서버 정상 작동 중"}


# 공기구 전체 목록 조회
@app.get("/tools")
async def get_tools():
    async with httpx.AsyncClient() as client:
        res = await client.get(
            f"{SUPABASE_URL}/rest/v1/tools?select=*&order=created_at.desc",
            headers=HEADERS,
        )
    return res.json()


# 공기구 추가 (사진 포함)
@app.post("/tools")
async def add_tool(
    name_ko: str = Form(...),
    name_vi: str = Form(...),
    keywords: str = Form(...),
    image: UploadFile = File(None),
):
    image_url = ""

    # 사진이 있으면 Supabase Storage에 업로드
    if image:
        ext = image.filename.split(".")[-1]
        filename = f"{uuid.uuid4()}.{ext}"
        file_bytes = await image.read()

        upload_headers = {
            "apikey": SUPABASE_KEY,
            "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": image.content_type,
        }
        async with httpx.AsyncClient() as client:
            upload_res = await client.post(
                f"{SUPABASE_URL}/storage/v1/object/tool-images/{filename}",
                headers=upload_headers,
                content=file_bytes,
            )
        if upload_res.status_code in (200, 201):
            image_url = f"{SUPABASE_URL}/storage/v1/object/public/tool-images/{filename}"

    # DB에 저장
    keyword_list = [k.strip() for k in keywords.split(",")]
    data = {
        "name_ko": name_ko,
        "name_vi": name_vi,
        "keywords": keyword_list,
        "image_url": image_url,
    }
    async with httpx.AsyncClient() as client:
        res = await client.post(
            f"{SUPABASE_URL}/rest/v1/tools",
            headers={**HEADERS, "Prefer": "return=representation"},
            json=data,
        )
    return res.json()


# 공기구 삭제
@app.delete("/tools/{tool_id}")
async def delete_tool(tool_id: int):
    async with httpx.AsyncClient() as client:
        res = await client.delete(
            f"{SUPABASE_URL}/rest/v1/tools?id=eq.{tool_id}",
            headers=HEADERS,
        )
    return {"result": "삭제 완료"}


# 음성 키워드로 공기구 검색
@app.get("/tools/search")
async def search_tool(keyword: str):
    async with httpx.AsyncClient() as client:
        res = await client.get(
            f"{SUPABASE_URL}/rest/v1/tools?select=*",
            headers=HEADERS,
        )
    tools = res.json()

    keyword_lower = keyword.lower().replace(" ", "")
    for tool in tools:
        for kw in tool.get("keywords", []):
            if keyword_lower in kw.lower().replace(" ", ""):
                return tool

    raise HTTPException(status_code=404, detail="해당 공기구를 찾을 수 없습니다")
