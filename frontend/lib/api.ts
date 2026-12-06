export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export type Experience = { title: string; company: string; dates: string; bullets: string[] };
export type Resume = {
  name: string;
  contact: string;
  summary: string;
  skills: string[];
  experience: Experience[];
  projects: { name: string; bullets: string[] }[];
  education: string[];
  certifications: string[];
};
export type Change = { section: string; before: string; after: string };
export type Result = {
  original_match_score: number;
  customized_match_score: number;
  ats_score: number;
  resume: Resume;
  missing_keywords: string[];
  changes: Change[];
  cover_letter: string | null;
};

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return "Some input was invalid. Check the job description and file.";
  } catch {
    /* fall through */
  }
  return `Request failed (${res.status}). Try again.`;
}

export async function customize(form: FormData): Promise<Result> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/customize`, { method: "POST", body: form });
  } catch {
    throw new Error("Cannot reach the server. Check your connection and try again.");
  }
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

export async function downloadResume(resume: Resume, format: "pdf" | "docx" | "txt") {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/download`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ resume, format }),
    });
  } catch {
    throw new Error("Cannot reach the server. Check your connection and try again.");
  }
  if (!res.ok) throw new Error(await errorMessage(res));
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = `tailored-resume.${format}`;
  a.click();
  URL.revokeObjectURL(url);
}
