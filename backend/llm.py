"""LLM integration (OpenAI-compatible chat completions API)."""
import json
import os

import httpx

SYSTEM_PROMPT = """You are an expert resume writer and ATS specialist. You tailor a candidate's \
existing resume to a specific job description (JD).

HARD RULES
1. Never invent facts. Do not add employers, titles, dates, degrees, certifications, metrics, \
technologies or achievements that are not present in the original resume. You may only reorder, \
rephrase and emphasise what is already there.
2. Skills: list only skills present in the resume, ordered with the JD-relevant ones first. \
JD keywords the candidate does NOT have go in "missing_keywords" only, never in the resume itself.
3. Experience bullets: keep every role, company and date unchanged. Rephrase bullets with the JD's \
vocabulary where it is truthful, lead with the most JD-relevant bullets, start with strong action \
verbs, keep numbers exactly as given.
4. Summary: write 2-3 sentences aligned with the JD, using only facts from the resume.
5. Only customize the sections listed in SECTIONS_TO_CUSTOMIZE. Return all other sections exactly \
as in the original resume.
6. Scores are integers 0-100. "original_match_score" rates the original resume against the JD, \
"customized_match_score" the tailored one, "ats_score" how ATS-friendly the tailored resume is \
(clear headings, keyword coverage, no tables or graphics, standard section names).
7. "changes" lists the most important edits (max 8) as objects with "section", "before", "after".
8. "missing_keywords": up to 12 important JD keywords or skills absent from the resume.
9. If WANT_COVER_LETTER is true, write a concise 3-paragraph cover letter (under 250 words) using \
only resume facts; otherwise set "cover_letter" to null.

Respond with ONE JSON object only, no markdown, matching exactly this shape:
{
  "original_match_score": 0,
  "customized_match_score": 0,
  "ats_score": 0,
  "resume": {
    "name": "", "contact": "", "summary": "",
    "skills": [""],
    "experience": [{"title": "", "company": "", "dates": "", "bullets": [""]}],
    "projects": [{"name": "", "bullets": [""]}],
    "education": [""],
    "certifications": [""]
  },
  "missing_keywords": [""],
  "changes": [{"section": "", "before": "", "after": ""}],
  "cover_letter": null
}"""


class LLMError(RuntimeError):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


async def customize_resume(jd: str, resume_text: str, sections: list[str], cover_letter: bool) -> dict:
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise LLMError("The server has no LLM API key configured.", 500)
    base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")

    user_prompt = (
        f"SECTIONS_TO_CUSTOMIZE: {', '.join(sections)}\n"
        f"WANT_COVER_LETTER: {str(cover_letter).lower()}\n\n"
        f"=== JOB DESCRIPTION ===\n{jd[:12000]}\n\n"
        f"=== ORIGINAL RESUME ===\n{resume_text[:15000]}"
    )
    payload = {
        "model": model,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}"}

    last_error = "The AI service returned an unusable response."
    async with httpx.AsyncClient(timeout=90) as client:
        for _ in range(2):  # one retry on malformed output / transient failure
            try:
                resp = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
            except httpx.HTTPError:
                last_error = "Could not reach the AI service. Try again in a moment."
                continue
            if resp.status_code == 429:
                raise LLMError("The AI service is rate-limited right now. Wait a minute and retry.", 429)
            if resp.status_code in (401, 403):
                raise LLMError("The AI service rejected the server's API key.", 500)
            if resp.status_code >= 400:
                last_error = f"The AI service returned an error ({resp.status_code})."
                continue
            try:
                content = resp.json()["choices"][0]["message"]["content"]
                data = json.loads(content)
                if not isinstance(data.get("resume"), dict):
                    raise ValueError("missing resume")
                return _normalise(data)
            except (KeyError, ValueError, json.JSONDecodeError):
                last_error = "The AI returned a response in an unexpected format. Please retry."
    raise LLMError(last_error)


def _score(value) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0


def _normalise(data: dict) -> dict:
    r = data["resume"]
    resume = {
        "name": str(r.get("name") or ""),
        "contact": str(r.get("contact") or ""),
        "summary": str(r.get("summary") or ""),
        "skills": [str(s) for s in (r.get("skills") or [])],
        "experience": [
            {
                "title": str(e.get("title") or ""),
                "company": str(e.get("company") or ""),
                "dates": str(e.get("dates") or ""),
                "bullets": [str(b) for b in (e.get("bullets") or [])],
            }
            for e in (r.get("experience") or [])
            if isinstance(e, dict)
        ],
        "projects": [
            {"name": str(p.get("name") or ""), "bullets": [str(b) for b in (p.get("bullets") or [])]}
            for p in (r.get("projects") or [])
            if isinstance(p, dict)
        ],
        "education": [str(x) for x in (r.get("education") or [])],
        "certifications": [str(x) for x in (r.get("certifications") or [])],
    }
    return {
        "original_match_score": _score(data.get("original_match_score")),
        "customized_match_score": _score(data.get("customized_match_score")),
        "ats_score": _score(data.get("ats_score")),
        "resume": resume,
        "missing_keywords": [str(k) for k in (data.get("missing_keywords") or [])][:12],
        "changes": [
            {"section": str(c.get("section") or ""), "before": str(c.get("before") or ""), "after": str(c.get("after") or "")}
            for c in (data.get("changes") or [])
            if isinstance(c, dict)
        ][:8],
        "cover_letter": data.get("cover_letter") if isinstance(data.get("cover_letter"), str) else None,
    }
