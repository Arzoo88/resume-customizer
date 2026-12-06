import os
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

load_dotenv()

from exporters import to_docx, to_pdf, to_text  # noqa: E402
from llm import LLMError, customize_resume  # noqa: E402
from parsing import MAX_FILE_BYTES, ResumeParseError, extract_resume_text  # noqa: E402

MIN_JD_CHARS = 50
ALL_SECTIONS = ["summary", "skills", "experience", "projects"]

app = FastAPI(title="Resume Customizer API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/customize")
async def customize(
    jd: str = Form(...),
    resume: UploadFile = File(...),
    sections: str = Form(",".join(ALL_SECTIONS)),
    cover_letter: bool = Form(False),
):
    jd = jd.strip()
    if len(jd) < MIN_JD_CHARS:
        raise HTTPException(400, f"Job description is too short. Paste at least {MIN_JD_CHARS} characters.")
    chosen = [s for s in (x.strip().lower() for x in sections.split(",")) if s in ALL_SECTIONS]
    if not chosen:
        raise HTTPException(400, "Select at least one section to customize.")

    data = await resume.read(MAX_FILE_BYTES + 1)
    try:
        text = extract_resume_text(resume.filename or "", data)
    except ResumeParseError as exc:
        raise HTTPException(400, str(exc))

    try:
        result = await customize_resume(jd, text, chosen, cover_letter)
    except LLMError as exc:
        raise HTTPException(exc.status, str(exc))
    return result


class DownloadRequest(BaseModel):
    resume: dict
    format: Literal["docx", "pdf", "txt"]


@app.post("/api/download")
def download(req: DownloadRequest):
    r = req.resume
    if req.format == "docx":
        return Response(to_docx(r), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": 'attachment; filename="tailored-resume.docx"'})
    if req.format == "pdf":
        return Response(to_pdf(r), media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="tailored-resume.pdf"'})
    return Response(to_text(r), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="tailored-resume.txt"'})
