"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import WordRichEditor from "./WordRichEditor";
import { FrontMatterData, ProjectChapter, ProjectDetail } from "./types";

export type Stage4SectionKey =
  | "cover"
  | "kata_pengantar"
  | "daftar_isi"
  | "bab_1"
  | "bab_2"
  | "bab_3"
  | "bab_4"
  | "bab_5"
  | "daftar_pustaka";

function escapeHtmlSafe(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function buildKataPengantarTemplateHtml(project: ProjectDetail, fm: FrontMatterData): string {
  const deg = (project.degreeLevel || "S1").toUpperCase();
  const workLabel = deg === "S2" ? "tesis" : deg === "KTI" ? "karya tulis ilmiah" : "skripsi";
  const safeTitle = escapeHtmlSafe((project.title || "Judul Penelitian").trim());
  const safeMajor = escapeHtmlSafe((project.major || "Program Studi Terkait").trim());
  const safeFaculty = escapeHtmlSafe((fm.faculty || "").trim());
  const safeUniv = escapeHtmlSafe((fm.university || "Universitas").trim());
  const facultyClause = safeFaculty ? `, ${safeFaculty}` : "";
  const univClause = safeUniv ? `, ${safeUniv}` : "";

  const adv1 = escapeHtmlSafe((fm.advisor1 || "").trim());
  const adv2 = escapeHtmlSafe((fm.advisor2 || "").trim());
  let advisorLine =
    "Bapak/Ibu Dosen Pembimbing yang telah meluangkan waktu, memberikan arahan, serta masukan berharga selama proses penyusunan naskah ini.";
  if (adv1 && adv2) {
    advisorLine = `${adv1} selaku Dosen Pembimbing I dan ${adv2} selaku Dosen Pembimbing II yang telah meluangkan waktu, memberikan arahan, serta masukan konstruktif selama proses penyusunan.`;
  } else if (adv1) {
    advisorLine = `${adv1} selaku Dosen Pembimbing yang telah meluangkan waktu, memberikan bimbingan, serta masukan berharga sejak penyusunan rancangan hingga penyelesaian naskah ini.`;
  }

  return (
    `<p>Puji syukur penulis panjatkan ke hadirat Tuhan Yang Maha Esa atas segala rahmat dan karunia-Nya ` +
    `sehingga penulis dapat menyelesaikan penyusunan ${workLabel} yang berjudul ` +
    `&ldquo;${safeTitle}&rdquo; pada Program Studi ${safeMajor}${facultyClause}${univClause}. ` +
    `Naskah ini disusun sebagai salah satu syarat akademik jenjang ${escapeHtmlSafe(deg)} dan merupakan ` +
    `karya orisinal yang disusun dengan penuh tanggung jawab ilmiah.</p>` +
    `<p>Penyusunan ${workLabel} ini tidak terlepas dari bantuan, bimbingan, dan dukungan dari berbagai pihak. ` +
    `Pada kesempatan ini, penulis menyampaikan ucapan terima kasih yang tulus kepada:</p>` +
    `<ol>` +
    `<li>${advisorLine}</li>` +
    `<li>Pimpinan fakultas, ketua program studi, serta seluruh dosen dan staf pengajar ${safeUniv} atas ilmu dan dukungan akademik yang diberikan.</li>` +
    `<li>Orang tua, keluarga, sahabat, serta seluruh responden dan pihak terkait yang telah membantu kelancaran pengumpulan data penelitian.</li>` +
    `</ol>` +
    `<p>Penulis menyadari bahwa naskah ini masih memiliki keterbatasan. Oleh karena itu, kritik dan saran ` +
    `yang membangun sangat diharapkan demi penyempurnaan karya ilmiah ini. Semoga ${workLabel} ini dapat ` +
    `memberikan manfaat bagi pengembangan keilmuan maupun praktik di lapangan.</p>`
  );
}

/* ===================================================================== */
/* 1. COVER (HALAMAN SAMPUL) — FORM + LIVE PREVIEW KERTAS A4             */
/* ===================================================================== */

interface CoverSectionPanelProps {
  project: ProjectDetail;
  campusShortLabel: string;
  isSaving: boolean;
  onSaveCover: (payload: {
    major: string;
    frontMatter: Omit<FrontMatterData, "kataPengantarHtml">;
  }) => Promise<void>;
  onJumpToSection: (section: Stage4SectionKey) => void;
}

export function CoverSectionPanel({
  project,
  campusShortLabel,
  isSaving,
  onSaveCover,
  onJumpToSection,
}: CoverSectionPanelProps) {
  const fm = project.frontMatter;
  const [authorName, setAuthorName] = useState(fm?.authorName || "");
  const [studentId, setStudentId] = useState(fm?.studentId || "");
  const [faculty, setFaculty] = useState(fm?.faculty || "");
  const [major, setMajor] = useState(project.major || "");
  const [university, setUniversity] = useState(fm?.university || "");
  const [city, setCity] = useState(fm?.city || "");
  const [year, setYear] = useState(fm?.year || "2026");
  const [advisor1, setAdvisor1] = useState(fm?.advisor1 || "");
  const [advisor2, setAdvisor2] = useState(fm?.advisor2 || "");

  useEffect(() => {
    setAuthorName(fm?.authorName || "");
    setStudentId(fm?.studentId || "");
    setFaculty(fm?.faculty || "");
    setMajor(project.major || "");
    setUniversity(fm?.university || "");
    setCity(fm?.city || "");
    setYear(fm?.year || "2026");
    setAdvisor1(fm?.advisor1 || "");
    setAdvisor2(fm?.advisor2 || "");
  }, [
    project.id,
    project.major,
    fm?.authorName,
    fm?.studentId,
    fm?.faculty,
    fm?.university,
    fm?.city,
    fm?.year,
    fm?.advisor1,
    fm?.advisor2,
  ]);

  const workLabel =
    project.degreeLevel.toUpperCase() === "S2"
      ? "TESIS"
      : project.degreeLevel.toUpperCase() === "KTI"
      ? "KARYA TULIS ILMIAH"
      : "SKRIPSI";

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    await onSaveCover({
      major: major.trim(),
      frontMatter: {
        authorName: authorName.trim(),
        studentId: studentId.trim(),
        faculty: faculty.trim(),
        university: university.trim(),
        city: city.trim(),
        year: year.trim() || "2026",
        advisor1: advisor1.trim(),
        advisor2: advisor2.trim(),
      },
    });
  }

  return (
    <div className="npp-cover-split">
      {/* Kolom Kiri: Formulir Identitas Halaman Sampul */}
      <div className="npp-panel-card">
        <div className="studio-panel-head" style={{ marginBottom: 14 }}>
          <div>
            <span className="npp-section-tag">Bagian Awal &bull; 0 Kredit</span>
            <h3 className="studio-card-heading">Data Halaman Sampul (Cover)</h3>
            <p className="studio-card-sub">
              Isian di bawah ini langsung tampil pada pratinjau sampul di samping dan otomatis
              dicetak rapi pada halaman pertama file Word (.docx) Anda.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="studio-form">
          <div className="studio-form-grid-2">
            <div className="field">
              <label htmlFor="cover-author">
                Nama Lengkap Penulis <span className="req-star">*</span>
              </label>
              <input
                id="cover-author"
                type="text"
                value={authorName}
                onChange={(e) => setAuthorName(e.target.value)}
                placeholder="Contoh: Raka Pratama Wijaya"
              />
            </div>
            <div className="field">
              <label htmlFor="cover-nim">
                NIM / NPM <span className="req-star">*</span>
              </label>
              <input
                id="cover-nim"
                type="text"
                value={studentId}
                onChange={(e) => setStudentId(e.target.value)}
                placeholder="Contoh: 21/481920/EK/23890"
              />
            </div>
          </div>

          <div className="studio-form-grid-2">
            <div className="field">
              <label htmlFor="cover-faculty">Fakultas</label>
              <input
                id="cover-faculty"
                type="text"
                value={faculty}
                onChange={(e) => setFaculty(e.target.value)}
                placeholder="Contoh: Fakultas Ekonomika dan Bisnis"
              />
            </div>
            <div className="field">
              <label htmlFor="cover-major">Program Studi / Jurusan</label>
              <input
                id="cover-major"
                type="text"
                value={major}
                onChange={(e) => setMajor(e.target.value)}
                placeholder="Contoh: Manajemen Pemasaran"
              />
            </div>
          </div>

          <div className="studio-form-grid-2">
            <div className="field">
              <label htmlFor="cover-univ">Nama Universitas / Perguruan Tinggi</label>
              <input
                id="cover-univ"
                type="text"
                value={university}
                onChange={(e) => setUniversity(e.target.value)}
                placeholder="Contoh: Universitas Gadjah Mada"
              />
            </div>
            <div className="studio-form-grid-2" style={{ gap: 10 }}>
              <div className="field">
                <label htmlFor="cover-city">Kota Kampus</label>
                <input
                  id="cover-city"
                  type="text"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Contoh: Yogyakarta"
                />
              </div>
              <div className="field">
                <label htmlFor="cover-year">Tahun</label>
                <input
                  id="cover-year"
                  type="text"
                  value={year}
                  onChange={(e) => setYear(e.target.value)}
                  placeholder="2026"
                />
              </div>
            </div>
          </div>

          <div className="studio-form-grid-2">
            <div className="field">
              <label htmlFor="cover-adv1">Dosen Pembimbing I (Opsional)</label>
              <input
                id="cover-adv1"
                type="text"
                value={advisor1}
                onChange={(e) => setAdvisor1(e.target.value)}
                placeholder="Contoh: Dr. Hendra Kusuma, M.B.A."
              />
            </div>
            <div className="field">
              <label htmlFor="cover-adv2">Dosen Pembimbing II (Opsional)</label>
              <input
                id="cover-adv2"
                type="text"
                value={advisor2}
                onChange={(e) => setAdvisor2(e.target.value)}
                placeholder="Kosongkan jika hanya 1 pembimbing"
              />
            </div>
          </div>

          <div className="action-row" style={{ marginTop: 6 }}>
            <button type="submit" className="btn npp-btn-navy" disabled={isSaving}>
              {isSaving ? "Menyimpan Cover..." : "Simpan Cover (Gratis)"}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onJumpToSection("kata_pengantar")}
            >
              Lanjut ke Kata Pengantar &rarr;
            </button>
          </div>
        </form>
      </div>

      {/* Kolom Kanan: Pratinjau Kertas Halaman Sampul (Live Preview A4) */}
      <div className="npp-panel-card npp-preview-container">
        <div className="studio-panel-head" style={{ marginBottom: 12 }}>
          <div>
            <span className="badge-soft">Pratinjau Langsung Kertas A4</span>
            <h3 className="studio-card-heading" style={{ marginTop: 6 }}>
              Tampilan Halaman Sampul
            </h3>
          </div>
        </div>

        <div className="a4-cover-sheet" aria-label="Pratinjau halaman sampul skripsi">
          <div className="a4-cover-top">
            <div className="a4-cover-type">{workLabel}</div>
            <div className="a4-cover-title">{project.title.toUpperCase()}</div>
            <p className="a4-cover-purpose">
              Diajukan untuk Memenuhi Sebagian Persyaratan Memperoleh Gelar Akademik Jenjang{" "}
              {project.degreeLevel}
            </p>
          </div>

          <div className="a4-cover-emblem" aria-hidden="true">
            <span>{campusShortLabel || "A4"}</span>
          </div>

          <div className="a4-cover-middle">
            <div className="a4-cover-by">Disusun oleh:</div>
            <div className={`a4-cover-name ${authorName.trim() ? "" : "a4-placeholder"}`}>
              {authorName.trim() || "[Nama Lengkap Mahasiswa]"}
            </div>
            <div className={`a4-cover-nim ${studentId.trim() ? "" : "a4-placeholder"}`}>
              NIM: {studentId.trim() || "[Isi NIM / NPM Anda]"}
            </div>

            {(advisor1.trim() || advisor2.trim()) && (
              <div className="a4-cover-advisors">
                <div className="a4-cover-adv-label">Dosen Pembimbing:</div>
                {advisor1.trim() && (
                  <div>
                    {advisor2.trim() ? `Pembimbing I: ${advisor1.trim()}` : advisor1.trim()}
                  </div>
                )}
                {advisor2.trim() && <div>Pembimbing II: {advisor2.trim()}</div>}
              </div>
            )}
          </div>

          <div className="a4-cover-footer">
            {major.trim() && <div>PROGRAM STUDI {major.trim().toUpperCase()}</div>}
            {faculty.trim() && <div>{faculty.trim().toUpperCase()}</div>}
            <div>{(university.trim() || "UNIVERSITAS ANDA").toUpperCase()}</div>
            {city.trim() && <div>{city.trim().toUpperCase()}</div>}
            <div>{year.trim() || "2026"}</div>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ===================================================================== */
/* 2. KATA PENGANTAR — EDITOR LANGSUNG + TEMPLAT GRATIS                  */
/* ===================================================================== */

interface KataPengantarSectionPanelProps {
  project: ProjectDetail;
  isSaving: boolean;
  onSaveKataPengantar: (nextHtml: string) => Promise<void>;
  onJumpToSection: (section: Stage4SectionKey) => void;
}

export function KataPengantarSectionPanel({
  project,
  isSaving,
  onSaveKataPengantar,
  onJumpToSection,
}: KataPengantarSectionPanelProps) {
  const fm: FrontMatterData = project.frontMatter || {
    authorName: "",
    studentId: "",
    faculty: "",
    university: "",
    city: "",
    year: "2026",
    advisor1: "",
    advisor2: "",
    kataPengantarHtml: "",
  };

  const [draftHtml, setDraftHtml] = useState(
    fm.kataPengantarHtml || buildKataPengantarTemplateHtml(project, fm)
  );
  const [editorRevision, setEditorRevision] = useState(0);
  const [hasUnsaved, setHasUnsaved] = useState(false);

  useEffect(() => {
    const incoming = fm.kataPengantarHtml || buildKataPengantarTemplateHtml(project, fm);
    setDraftHtml(incoming);
    setEditorRevision((prev) => prev + 1);
    setHasUnsaved(false);
  }, [project.id, fm.kataPengantarHtml]);

  const wordCount = useMemo(() => {
    const plain = draftHtml.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    return plain ? plain.split(" ").length : 0;
  }, [draftHtml]);

  function handleResetTemplate() {
    const freshTemplate = buildKataPengantarTemplateHtml(project, fm);
    setDraftHtml(freshTemplate);
    setEditorRevision((prev) => prev + 1);
    setHasUnsaved(true);
  }

  async function handleSave() {
    await onSaveKataPengantar(draftHtml);
    setHasUnsaved(false);
  }

  const cityYear = fm.city.trim() ? `${fm.city.trim()}, ${fm.year || "2026"}` : fm.year || "2026";
  const authorDisplay = fm.authorName.trim() || "[Nama Lengkap Penulis]";

  return (
    <div className="npp-panel-card">
      <div className="editor-topbar" style={{ marginBottom: 14 }}>
        <div>
          <span className="npp-section-tag">Bagian Awal &bull; Halaman i &bull; 0 Kredit</span>
          <h3 className="studio-card-heading" style={{ marginTop: 4 }}>
            Kata Pengantar
          </h3>
          <div className="editor-status-line" style={{ marginTop: 4 }}>
            <span className={`save-dot save-dot-${isSaving ? "saving" : hasUnsaved ? "unsaved" : "saved"}`} />
            <span>
              {isSaving
                ? "Menyimpan Kata Pengantar..."
                : hasUnsaved
                ? "Ada perubahan belum disimpan"
                : "Tersimpan di proyek"}
            </span>
            <span>&bull;</span>
            <span>{wordCount} kata</span>
          </div>
        </div>

        <div className="action-row">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={handleResetTemplate}
          >
            Isi Ulang Templat Kata Pengantar (Gratis)
          </button>
          <button
            type="button"
            className="btn npp-btn-navy btn-sm"
            disabled={isSaving}
            onClick={handleSave}
          >
            {isSaving ? "Menyimpan..." : "Simpan Kata Pengantar (Gratis)"}
          </button>
        </div>
      </div>

      <WordRichEditor
        chapterKey={`kata-pengantar-${project.id}-${editorRevision}`}
        contentHtml={draftHtml}
        placeholderText="Tulis Kata Pengantar ucapan syukur dan terima kasih Anda di sini..."
        onChange={(nextHtml) => {
          setDraftHtml(nextHtml);
          setHasUnsaved(true);
        }}
      />

      <div className="a4-kp-signature-box">
        <div className="a4-kp-sig-note">
          <span>
            Bagian tanda tangan di samping otomatis ditambahkan di akhir halaman Kata Pengantar saat
            file Word diunduh.
          </span>
          {!fm.authorName.trim() && (
            <button
              type="button"
              className="link-btn"
              onClick={() => onJumpToSection("cover")}
            >
              Isi Nama Penulis di Cover &rarr;
            </button>
          )}
        </div>
        <div className="a4-kp-sig-preview">
          <div>{cityYear}</div>
          <div>Penulis,</div>
          <div style={{ height: 26 }} />
          <strong>{authorDisplay}</strong>
        </div>
      </div>

      <div className="action-row" style={{ marginTop: 14, justifyContent: "space-between" }}>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => onJumpToSection("cover")}
        >
          &larr; Kembali ke Cover
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => onJumpToSection("daftar_isi")}
        >
          Lihat Pratinjau Daftar Isi &rarr;
        </button>
      </div>
    </div>
  );
}

/* ===================================================================== */
/* 3. DAFTAR ISI — PRATINJAU OTOMATIS (LIVE PREVIEW)                     */
/* ===================================================================== */

function extractHeadingsFromChapter(ch: ProjectChapter): { label: string; fromOutline: boolean }[] {
  const html = ch.contentHtml || "";
  const headingMatches: string[] = [];
  const headingRegex = /<h[23][^>]*>([\s\S]*?)<\/h[23]>/gi;
  let match = headingRegex.exec(html);
  while (match !== null) {
    const clean = match[1].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    const upper = clean.toUpperCase();
    const expectedMain = `${ch.chapterCode} ${ch.title}`.trim().toUpperCase();
    if (clean && upper !== expectedMain && upper !== ch.chapterCode.toUpperCase()) {
      headingMatches.push(clean);
    }
    match = headingRegex.exec(html);
  }

  if (headingMatches.length > 0) {
    return headingMatches.map((label) => ({ label, fromOutline: false }));
  }

  if (ch.outline?.subchapters?.length) {
    return ch.outline.subchapters.map((sub) => ({
      label: `${sub.code} ${sub.title}`,
      fromOutline: true,
    }));
  }

  return [];
}

interface DaftarIsiSectionPanelProps {
  project: ProjectDetail;
  onJumpToSection: (section: Stage4SectionKey) => void;
  onJumpToExport: () => void;
}

export function DaftarIsiSectionPanel({
  project,
  onJumpToSection,
  onJumpToExport,
}: DaftarIsiSectionPanelProps) {
  const chaptersSorted = useMemo(
    () => [...project.chapters].sort((a, b) => a.chapterNumber - b.chapterNumber),
    [project.chapters]
  );

  return (
    <div className="npp-panel-card">
      <div className="studio-panel-head" style={{ marginBottom: 14 }}>
        <div>
          <span className="npp-section-tag">Bagian Awal &bull; Halaman ii &bull; Otomatis</span>
          <h3 className="studio-card-heading" style={{ marginTop: 4 }}>
            Pratinjau Daftar Isi Otomatis
          </h3>
          <p className="studio-card-sub">
            Susunan di bawah ini otomatis membaca struktur 9 bagian naskah Anda, termasuk seluruh
            judul subbab dari editor maupun kerangka Bab I sampai Bab V Penutup.
          </p>
        </div>
        <button type="button" className="btn npp-btn-emerald btn-sm" onClick={onJumpToExport}>
          Cek Mutu &amp; Unduh Word (.docx) &rarr;
        </button>
      </div>

      <div className="alert alert-info" style={{ marginBottom: 16 }}>
        <strong>Info Penomoran Halaman:</strong> Nomor halaman persis (Romawi kecil{" "}
        <code>i, ii</code> untuk bagian awal dan angka <code>1, 2, 3</code> mulai BAB I) akan
        otomatis diperbarui oleh Microsoft Word saat file <code>.docx</code> dibuka dan diklik{" "}
        <strong>Update Field</strong>.
      </div>

      <div className="a4-toc-sheet" aria-label="Pratinjau Daftar Isi Skripsi">
        <div className="a4-sheet-heading">DAFTAR ISI</div>

        <div className="a4-toc-list">
          <button
            type="button"
            className="a4-toc-row a4-toc-major"
            onClick={() => onJumpToSection("cover")}
          >
            <span className="a4-toc-label">HALAMAN SAMPUL (COVER)</span>
            <span className="a4-toc-dots" aria-hidden="true" />
            <span className="a4-toc-page">&mdash;</span>
          </button>

          <button
            type="button"
            className="a4-toc-row a4-toc-major"
            onClick={() => onJumpToSection("kata_pengantar")}
          >
            <span className="a4-toc-label">KATA PENGANTAR</span>
            <span className="a4-toc-dots" aria-hidden="true" />
            <span className="a4-toc-page">i</span>
          </button>

          <div className="a4-toc-row a4-toc-major a4-toc-static">
            <span className="a4-toc-label">DAFTAR ISI</span>
            <span className="a4-toc-dots" aria-hidden="true" />
            <span className="a4-toc-page">ii</span>
          </div>

          {chaptersSorted.map((ch) => {
            const subItems = extractHeadingsFromChapter(ch);
            const targetKey = `bab_${ch.chapterNumber}` as Stage4SectionKey;
            const chapTitle =
              ch.chapterNumber === 5
                ? `${ch.chapterCode} ${(ch.title || "PENUTUP").toUpperCase()}`
                : `${ch.chapterCode} ${ch.title.toUpperCase()}`;
            return (
              <div key={ch.id} className="a4-toc-chapter-group">
                <button
                  type="button"
                  className="a4-toc-row a4-toc-major"
                  onClick={() => onJumpToSection(targetKey)}
                >
                  <span className="a4-toc-label">{chapTitle}</span>
                  <span className="a4-toc-dots" aria-hidden="true" />
                  <span className="a4-toc-page">Otomatis</span>
                </button>
                {subItems.map((sub, idx) => (
                  <button
                    key={`${ch.id}-sub-${idx}`}
                    type="button"
                    className="a4-toc-row a4-toc-sub"
                    onClick={() => onJumpToSection(targetKey)}
                  >
                    <span className="a4-toc-label">
                      {sub.label}
                      {sub.fromOutline && (
                        <em className="a4-toc-outline-tag"> (dari kerangka)</em>
                      )}
                    </span>
                    <span className="a4-toc-dots" aria-hidden="true" />
                    <span className="a4-toc-page">&bull;</span>
                  </button>
                ))}
              </div>
            );
          })}

          <button
            type="button"
            className="a4-toc-row a4-toc-major"
            onClick={() => onJumpToSection("daftar_pustaka")}
          >
            <span className="a4-toc-label">
              DAFTAR PUSTAKA ({project.references.length} referensi)
            </span>
            <span className="a4-toc-dots" aria-hidden="true" />
            <span className="a4-toc-page">Otomatis</span>
          </button>
        </div>
      </div>
    </div>
  );
}

/* ===================================================================== */
/* 4. DAFTAR PUSTAKA — LEMBAR PRATINJAU AKADEMIK OTOMATIS                */
/* ===================================================================== */

interface DaftarPustakaSectionPanelProps {
  project: ProjectDetail;
  copiedRefs: boolean;
  onCopyAllReferences: () => void;
  onJumpToStage2: () => void;
}

export function DaftarPustakaSectionPanel({
  project,
  copiedRefs,
  onCopyAllReferences,
  onJumpToStage2,
}: DaftarPustakaSectionPanelProps) {
  const styleUpper = (project.citationStyle || "APA7").toUpperCase();
  const styleLabel =
    styleUpper === "IEEE" ? "IEEE" : styleUpper === "HARVARD" ? "Harvard" : "APA 7";

  const formattedEntries = useMemo(() => {
    const mapped = project.references.map((ref) => {
      const citationText =
        styleUpper === "IEEE"
          ? ref.citationIeee || ref.citationApa7 || ref.title
          : styleUpper === "HARVARD"
          ? ref.citationHarvard || ref.citationApa7 || ref.title
          : ref.citationApa7 || ref.title;
      return {
        id: ref.id,
        doiUrl: ref.doiUrl,
        citationText,
      };
    });

    if (styleUpper !== "IEEE") {
      mapped.sort((a, b) => a.citationText.localeCompare(b.citationText, "id"));
    }
    return mapped;
  }, [project.references, styleUpper]);

  return (
    <div className="npp-panel-card">
      <div className="studio-panel-head" style={{ marginBottom: 14 }}>
        <div>
          <span className="npp-section-tag">
            Bagian Akhir &bull; Gaya {styleLabel} &bull; {project.references.length} Jurnal Asli
          </span>
          <h3 className="studio-card-heading" style={{ marginTop: 4 }}>
            Lembar Daftar Pustaka Otomatis
          </h3>
          <p className="studio-card-sub">
            Seluruh jurnal ilmiah asli dari Bank Pustaka disusun otomatis sesuai gaya{" "}
            <strong>{styleLabel}</strong> dengan indentasi gantung rapi saat dicetak ke Word (.docx).
          </p>
        </div>

        <div className="action-row">
          {project.references.length > 0 && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onCopyAllReferences}
            >
              {copiedRefs ? "Tersalin ✓" : "Salin Semua Daftar Pustaka"}
            </button>
          )}
          <button type="button" className="btn npp-btn-navy btn-sm" onClick={onJumpToStage2}>
            + Cari &amp; Tambah Jurnal Asli (Tahap 2)
          </button>
        </div>
      </div>

      {formattedEntries.length === 0 ? (
        <div className="studio-empty-box">
          <strong>Daftar Pustaka masih kosong</strong>
          <p style={{ marginBottom: 12 }}>
            Tambahkan minimal 3 jurnal ilmiah asli di Tahap 2 (Bank Pustaka) agar Daftar Pustaka
            Anda tersusun otomatis di sini dan pada file Word final.
          </p>
          <button type="button" className="btn npp-btn-navy btn-sm" onClick={onJumpToStage2}>
            + Cari &amp; Tambah Jurnal Asli (Tahap 2)
          </button>
        </div>
      ) : (
        <div className="a4-bib-sheet" aria-label="Pratinjau lembar Daftar Pustaka">
          <div className="a4-sheet-heading">DAFTAR PUSTAKA</div>
          <div className="a4-bib-list">
            {formattedEntries.map((entry, idx) => {
              const displayLine =
                styleUpper === "IEEE" && !entry.citationText.trim().startsWith("[")
                  ? `[${idx + 1}] ${entry.citationText}`
                  : entry.citationText;
              return (
                <div key={entry.id} className="a4-bib-entry">
                  <p className="a4-bib-text">{displayLine}</p>
                  {entry.doiUrl && (
                    <a
                      href={entry.doiUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="a4-bib-link"
                    >
                      Buka Jurnal Asli &rarr;
                    </a>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
