# Resume Customizer

A web app that takes a job description (JD) and a resume (PDF or DOCX) and uses an LLM to tailor the resume to that role. You can view the result, see what changed, and download it as PDF, DOCX or TXT.

**Live app:** `<add your Vercel URL here>`
**API:** `<add your Render URL here>/docs`

## Features

Required
- JD text area with validation (non-empty, minimum 50 characters)
- PDF and DOCX upload, file name and size shown, 5 MB limit, text parsed on the backend
- LLM tailoring: rewritten summary, JD-relevant skills first, reordered and rephrased experience bullets, missing keywords
- Clean resume view and download as PDF, DOCX or TXT
- Error handling for invalid file type, large file, empty or scanned file, empty inputs, rate limits and LLM failures

Bonus
- Match score before and after tailoring
- ATS readiness score
- Diff view (word-level highlights for the main edits)
- Multiple versions in one session, switchable as tabs
- Section-wise customization (Summary, Skills, Experience, Projects)
- Cover letter generator

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Next.js 14 (App Router), React 18, TypeScript, plain CSS |
| Backend | Python, FastAPI |
| Parsing | pdfplumber (PDF), python-docx (DOCX) |
| Export | reportlab (PDF), python-docx (DOCX) |
| LLM | Groq, model `llama-3.3-70b-versatile` (OpenAI-compatible API) |
| Hosting | Vercel (frontend), Render (backend) |

**LLM provider:** the backend talks to any OpenAI-compatible chat-completions endpoint. Defaults to Groq. To use Gemini, set `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai` and `LLM_MODEL=gemini-2.0-flash`. No code change needed.

## Architecture

```
Next.js frontend  --multipart POST /api/customize-->  FastAPI backend
 (JD, file, options)                                   1. validate input
                                                       2. extract text (pdfplumber / python-docx)
                                                       3. prompt + call LLM (JSON mode, 1 retry)
                                                       4. normalise and return structured JSON
        <--------------- JSON result -----------------
 view / diff / scores
        --JSON POST /api/download-->  render PDF / DOCX / TXT  --> file
```

The LLM returns a structured resume (summary, skills, experience, projects, education, certifications) plus scores, missing keywords, a change list and an optional cover letter. The backend validates and normalises this before sending it to the UI, so a malformed model response never crashes the page.

### Prompt design
The system prompt in `backend/llm.py` enforces:
- No invented facts: no new employers, dates, metrics or technologies. Only reorder and rephrase what is in the resume.
- JD keywords the candidate lacks go to `missing_keywords`, never into the resume.
- Only the sections the user selected are rewritten, the rest is returned unchanged.
- Strict JSON output with a fixed schema.

## Run locally

Requirements: Python 3.10+, Node 18+, an LLM API key (free Groq key: https://console.groq.com/keys).

Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # then set LLM_API_KEY
uvicorn main:app --reload --port 8000
```

Frontend
```bash
cd frontend
npm install
cp .env.example .env.local                            # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```
Open http://localhost:3000.

## Deploy

Backend on Render: New Web Service, root directory `backend`, build `pip install -r requirements.txt`, start `uvicorn main:app --host 0.0.0.0 --port $PORT`. Set `LLM_API_KEY` and `FRONTEND_ORIGINS` (your Vercel URL). A `render.yaml` is included.

Frontend on Vercel: import the repo, root directory `frontend`, set `NEXT_PUBLIC_API_URL` to the Render URL.

## Known limitations and trade-offs

- Scanned or image-only PDFs are rejected (no OCR). Upload a text-based PDF or DOCX.
- The output is re-rendered from structured data, so the original resume's layout and fonts are not preserved.
- The LLM can still occasionally rephrase imperfectly. Review the result before sending it.
- Match and ATS scores are LLM estimates, not a real ATS simulation.
- Responses are not streamed. A request takes roughly 5 to 20 seconds.
- Render's free tier sleeps when idle, so the first request after a pause can take about 30 seconds.
- No authentication or database. Versions live in the browser session only.
