"use client";

import { diffWords } from "diff";
import { useRef, useState } from "react";
import { customize, downloadResume, type Result } from "@/lib/api";

const MIN_JD = 50;
const MAX_BYTES = 5 * 1024 * 1024;
const SECTIONS = [
  { id: "summary", label: "Summary" },
  { id: "skills", label: "Skills" },
  { id: "experience", label: "Experience" },
  { id: "projects", label: "Projects" },
];

function formatSize(bytes: number) {
  return bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}

function Diff({ before, after }: { before: string; after: string }) {
  return (
    <p>
      {diffWords(before, after).map((part, i) =>
        part.added ? <ins key={i}>{part.value}</ins> : part.removed ? <del key={i}>{part.value}</del> : <span key={i}>{part.value}</span>
      )}
    </p>
  );
}

export default function Home() {
  const [jd, setJd] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [sections, setSections] = useState<string[]>(SECTIONS.map((s) => s.id));
  const [coverLetter, setCoverLetter] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [versions, setVersions] = useState<Result[]>([]);
  const [active, setActive] = useState(0);
  const [tab, setTab] = useState<"resume" | "changes" | "keywords" | "letter">("resume");
  const inputRef = useRef<HTMLInputElement>(null);

  function pickFile(f: File | null) {
    setError("");
    if (!f) return setFile(null);
    const name = f.name.toLowerCase();
    if (!name.endsWith(".pdf") && !name.endsWith(".docx")) {
      setFile(null);
      return setError("Unsupported file type. Upload a PDF or DOCX file.");
    }
    if (f.size > MAX_BYTES) {
      setFile(null);
      return setError("File is too large. Maximum size is 5 MB.");
    }
    setFile(f);
  }

  function toggleSection(id: string) {
    setSections((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (jd.trim().length < MIN_JD) return setError(`Paste the full job description (at least ${MIN_JD} characters).`);
    if (!file) return setError("Upload your resume as a PDF or DOCX file.");
    if (sections.length === 0) return setError("Select at least one section to customize.");

    const form = new FormData();
    form.append("jd", jd);
    form.append("resume", file);
    form.append("sections", sections.join(","));
    form.append("cover_letter", String(coverLetter));

    setLoading(true);
    try {
      const data = await customize(form);
      setVersions((v) => {
        const next = [...v, data];
        setActive(next.length - 1);
        return next;
      });
      setResult(data);
      setTab("resume");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setLoading(false);
    }
  }

  async function download(format: "pdf" | "docx" | "txt") {
    if (!result) return;
    try {
      await downloadResume(result.resume, format);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed.");
    }
  }

  function selectVersion(i: number) {
    setActive(i);
    setResult(versions[i]);
  }

  const r = result?.resume;

  return (
    <main className="shell">
      <header className="top">
        <h1>Resume Customizer</h1>
        <p>Paste a job description, upload your resume, and get a version rewritten for that role. Nothing is added that is not already in your resume.</p>
      </header>

      <div className="grid">
        <form className="panel" onSubmit={submit} noValidate>
          <label className="field">
            <span>Job description</span>
            <textarea value={jd} onChange={(e) => setJd(e.target.value)} placeholder="Paste the full job description here" />
            <div className="counter">{jd.trim().length} characters</div>
          </label>

          <div className="field">
            <span>Resume</span>
            <label className="drop">
              <input ref={inputRef} type="file" accept=".pdf,.docx" onChange={(e) => pickFile(e.target.files?.[0] ?? null)} />
              {file ? (
                <>
                  <div className="file-name">{file.name}</div>
                  <div className="hint">{formatSize(file.size)} · click to replace</div>
                </>
              ) : (
                <>
                  <div className="file-name">Choose a file</div>
                  <div className="hint">PDF or DOCX, up to 5 MB</div>
                </>
              )}
            </label>
          </div>

          <fieldset className="field" style={{ border: 0, padding: 0, margin: "0 0 18px" }}>
            <legend style={{ fontWeight: 600, marginBottom: 6, padding: 0 }}>Sections to customize</legend>
            <div className="checks">
              {SECTIONS.map((s) => (
                <label key={s.id} className="check">
                  <input type="checkbox" checked={sections.includes(s.id)} onChange={() => toggleSection(s.id)} />
                  {s.label}
                </label>
              ))}
            </div>
          </fieldset>

          <label className="check" style={{ marginBottom: 18 }}>
            <input type="checkbox" checked={coverLetter} onChange={(e) => setCoverLetter(e.target.checked)} />
            Also write a cover letter
          </label>

          <button className="btn full" disabled={loading} type="submit">
            {loading && <span className="spinner" aria-hidden />}
            {loading ? "Tailoring your resume…" : versions.length ? "Generate another version" : "Tailor my resume"}
          </button>
          {error && <div className="error" role="alert">{error}</div>}
        </form>

        <section aria-live="polite">
          {!result || !r ? (
            <div className="panel empty">
              <h2>Your tailored resume appears here</h2>
              <p>You will also see match score, ATS score, what changed, and keywords to add.</p>
            </div>
          ) : (
            <div className="panel">
              {versions.length > 1 && (
                <div className="tabs" role="tablist" aria-label="Versions">
                  {versions.map((_, i) => (
                    <button key={i} role="tab" aria-selected={active === i} className="tab" onClick={() => selectVersion(i)}>
                      Version {i + 1}
                    </button>
                  ))}
                </div>
              )}

              <div className="scores" style={{ marginBottom: 18 }}>
                <div className="score">
                  <b>{result.customized_match_score}%</b>
                  <small>Match with this job</small>
                  <div className="delta">
                    {result.customized_match_score >= result.original_match_score ? "+" : ""}
                    {result.customized_match_score - result.original_match_score} from {result.original_match_score}%
                  </div>
                </div>
                <div className="score">
                  <b>{result.ats_score}%</b>
                  <small>ATS readiness</small>
                </div>
                <div className="score">
                  <b>{result.missing_keywords.length}</b>
                  <small>Keywords missing</small>
                </div>
              </div>

              <div className="actions">
                <button className="btn" onClick={() => download("pdf")}>Download PDF</button>
                <button className="btn ghost" onClick={() => download("docx")}>Download DOCX</button>
                <button className="btn ghost" onClick={() => download("txt")}>Download TXT</button>
              </div>

              <div className="tabs" role="tablist">
                {([
                  ["resume", "Resume"],
                  ["changes", "What changed"],
                  ["keywords", "Missing keywords"],
                  ...(result.cover_letter ? [["letter", "Cover letter"]] : []),
                ] as [typeof tab, string][]).map(([id, label]) => (
                  <button key={id} role="tab" aria-selected={tab === id} className="tab" onClick={() => setTab(id)}>
                    {label}
                  </button>
                ))}
              </div>

              {tab === "resume" && (
                <article className="resume">
                  <h2>{r.name}</h2>
                  <div className="contact">{r.contact}</div>
                  {r.summary && (<><h3>Summary</h3><p>{r.summary}</p></>)}
                  {r.skills.length > 0 && (
                    <><h3>Skills</h3><div className="chips">{r.skills.map((s, i) => <span className="chip" key={i}>{s}</span>)}</div></>
                  )}
                  {r.experience.length > 0 && <h3>Experience</h3>}
                  {r.experience.map((e, i) => (
                    <div key={i}>
                      <div className="role">{e.title}, {e.company} <span>{e.dates}</span></div>
                      <ul>{e.bullets.map((b, j) => <li key={j}>{b}</li>)}</ul>
                    </div>
                  ))}
                  {r.projects.length > 0 && <h3>Projects</h3>}
                  {r.projects.map((p, i) => (
                    <div key={i}>
                      <div className="role">{p.name}</div>
                      <ul>{p.bullets.map((b, j) => <li key={j}>{b}</li>)}</ul>
                    </div>
                  ))}
                  {r.education.length > 0 && (<><h3>Education</h3>{r.education.map((x, i) => <p key={i}>{x}</p>)}</>)}
                  {r.certifications.length > 0 && (<><h3>Certifications</h3><ul>{r.certifications.map((x, i) => <li key={i}>{x}</li>)}</ul></>)}
                </article>
              )}

              {tab === "changes" && (
                <div>
                  {result.changes.length === 0 && <p className="hint">No individual edits were reported.</p>}
                  {result.changes.map((c, i) => (
                    <div className="change" key={i}>
                      <h4>{c.section}</h4>
                      <Diff before={c.before} after={c.after} />
                    </div>
                  ))}
                </div>
              )}

              {tab === "keywords" && (
                <div>
                  <p className="hint">The job description asks for these, but your resume does not mention them. Add one only if it is true for you.</p>
                  <div className="chips">
                    {result.missing_keywords.length === 0 ? <span>Nothing important is missing.</span> : result.missing_keywords.map((k, i) => <span className="chip miss" key={i}>{k}</span>)}
                  </div>
                </div>
              )}

              {tab === "letter" && result.cover_letter && <div className="letter">{result.cover_letter}</div>}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
