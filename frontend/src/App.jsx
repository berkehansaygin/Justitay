import React, { useMemo, useState } from "react";
import {
  Search,
  FileText,
  Calendar,
  Building2,
  AlertTriangle,
  ArrowLeft,
} from "lucide-react";
import justitayLogo from "./assets/justitay-logo.png";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5050/api/v1/";
const RESULTS_PER_PAGE = 10;
const SEARCH_PLACEHOLDER = "Örn: kiracının haksız şekilde evden çıkarılması";

function formatScore(score) {
  if (score === undefined || score === null) return "-";
  return `%${Math.round(score * 100)}`;
}

function outcomeTone(outcome) {
  if (outcome === "reversed") return "border-amber-200 bg-amber-50 text-amber-800";
  if (outcome === "affirmed" || outcome === "corrected_affirmed") {
    return "border-emerald-200 bg-emerald-50 text-emerald-800";
  }
  if (outcome === "rejected") return "border-slate-200 bg-slate-50 text-slate-700";
  return "border-slate-200 bg-white text-slate-600";
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function highlightSnippet(text, terms) {
  const uniqueTerms = Array.from(
    new Set((terms || []).filter((term) => term && term.length >= 3))
  ).sort((a, b) => b.length - a.length);

  if (!text || uniqueTerms.length === 0) return text;

  const regex = new RegExp(`(${uniqueTerms.map(escapeRegExp).join("|")})`, "giu");
  const parts = text.split(regex);

  return parts.map((part, index) =>
    uniqueTerms.some((term) => part.localeCompare(term, "tr", { sensitivity: "base" }) === 0) ? (
      <mark key={`${part}-${index}`} className="rounded bg-amber-200 px-1 text-slate-950">
        {part}
      </mark>
    ) : (
      <React.Fragment key={`${part}-${index}`}>{part}</React.Fragment>
    )
  );
}

function normalizeSearchResult(result) {
  const metadata = result.metadata || {};

  return {
    id: result.id,

    case_number:
      metadata.case_no && metadata.decision_no
        ? `${metadata.case_no} E. ${metadata.decision_no} K.`
        : metadata.case_number ||
          metadata.case_no ||
          metadata.decision_no ||
          `Karar #${result.id}`,

    court_name:
      result.mahkeme ||
      metadata.court ||
      metadata.court_name ||
      "Bilinmeyen Mahkeme",

    date:
      metadata.decision_date ||
      metadata.date ||
      "-",

    relevance_score:
      result.benzerlik_skoru ??
      result.relevance_score ??
      null,

    snippet:
      result.metin_ozeti ||
      result.snippet ||
      result.content ||
      "Bu karar için snippet bulunamadı.",

    highlight_terms: result.highlight_terms || [],

    topic:
      metadata.topic ||
      metadata.query ||
      "Yargıtay Kararı",

    outcome: metadata.outcome || "unknown",
    outcome_label: metadata.outcome_label || "Tespit edilemedi",
  };
}

function Header() {
  return (
    <header className="border-b border-[#E6D8B8] bg-[#F7F2E8]/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center px-6 py-5">
        <div className="flex items-center gap-5">
          <img
            src={justitayLogo}
            alt="Justitay logo"
            className="h-16 w-auto object-contain"
          />

          <div>
            <h1 className="logo-font text-4xl font-bold tracking-wide text-[#D99A00]">
              JUSTITAY
            </h1>
            <p className="mt-1 text-lg font-medium text-[#D99A00]">
              Powered by AI. Inspired by Justice.
            </p>
          </div>
        </div>

      </div>
    </header>
  );
}

function ErrorBox({ error }) {
  if (!error) return null;

  return (
    <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-5 text-red-800 shadow-sm">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5" size={22} />
        <div>
          <h3 className="font-semibold">{error.error || "Bir hata oluştu"}</h3>
          <p className="mt-1 text-sm">
            {error.message ||
              "İstek tamamlanamadı. Backend çalışıyor mu kontrol et."}
          </p>
          {error.code && (
            <p className="mt-2 text-xs text-red-600">Hata kodu: {error.code}</p>
          )}
        </div>
      </div>
    </div>
  );
}

function SearchHero({ query, setQuery, onSearch, loading }) {
  return (
    <section className="mx-auto max-w-6xl px-6 py-14">
      <div className="mx-auto flex max-w-4xl flex-col items-center text-center">
        <div className="w-full">

          <h2 className="mx-auto max-w-3xl text-4xl font-bold tracking-tight text-slate-950 md:text-5xl">
            Yargıtay kararlarını daha hızlı, daha anlamlı ara.
          </h2>

          <h2 className="hidden">
            Yargıtay kararlarını daha hızlı, daha anlamlı ara.
          </h2>

          <p className="mx-auto mt-5 max-w-2xl text-lg leading-8 text-slate-600">
            Aradığın konuyu yaz; Justitay benzer Yargıtay kararlarını bulup kısa
            özetleri, tarihleri ve dosya bilgileriyle birlikte gösterir.
          </p>

          <p className="hidden">
            Justitay, kullanıcı sorgusuna göre karar snippetlerini, metadata
            bilgisini ve benzerlik skorunu backend’den alarak kart formatında
            gösterir.
          </p>

          <div className="mx-auto mt-8 max-w-3xl rounded-3xl border border-slate-200 bg-white p-3 shadow-lg shadow-slate-200/60">
            <div className="flex flex-col gap-3 md:flex-row">
              <div className="relative flex-1">
                <Search
                  className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"
                  size={20}
                />
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") onSearch();
                  }}
                  placeholder={SEARCH_PLACEHOLDER}
                  className="h-14 w-full rounded-2xl border border-slate-200 bg-slate-50 pl-12 pr-4 text-slate-800 outline-none transition focus:border-slate-400 focus:bg-white"
                />
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") onSearch();
                  }}
                  placeholder="Örn: kiracının haksız şekilde evden çıkarılması"
                  className="hidden"
                />
              </div>

              <button
                onClick={onSearch}
                disabled={loading}
                className="h-14 rounded-2xl bg-slate-900 px-7 font-semibold text-white shadow-sm transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:bg-slate-400"
              >
                {loading ? "Aranıyor..." : "Ara"}
              </button>
            </div>
          </div>
        </div>

        <div className="hidden">
          <h3 className="mb-4 text-lg font-semibold text-slate-900">
            Frontend notları
          </h3>

          <div className="space-y-4 text-sm leading-6 text-slate-600">
            <p>
              <strong className="text-slate-900">Search endpoint:</strong>{" "}
              POST /api/v1/search
            </p>
            <p>
              <strong className="text-slate-900">Detail endpoint:</strong>{" "}
              GET /api/v1/cases/{"{id}"}
            </p>
            <p>
              Backend tarafında CORS ayarı yapıldı. Frontend portundan gelen
              isteklere izin veriliyor.
            </p>
            <p>
              Ana ekranda tam karar metni değil, sadece snippet ve metadata
              gösterilir. Tam metin karar detay sayfasında açılır.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

function ResultCard({ result, onOpen, searchQuery }) {
  return (
    <article className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-lg">
      <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-[#101828] px-3 py-1 text-xs font-semibold text-white">
              {searchQuery || result.topic}
            </span>

            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
              Alaka: {formatScore(result.relevance_score)}
            </span>
          </div>

          <h3 className="text-xl font-bold text-slate-950">
            {result.case_number}
          </h3>

          <div className="mt-3 flex flex-wrap gap-4 text-sm text-slate-500">
            <span className="flex items-center gap-1.5">
              <Building2 size={16} /> {result.court_name}
            </span>

            <span className="flex items-center gap-1.5">
              <Calendar size={16} /> {result.date}
            </span>
          </div>

          <p className="mt-4 leading-7 text-slate-700">
            {highlightSnippet(result.snippet, result.highlight_terms)}
          </p>
        </div>

        <button
          onClick={() => onOpen(result.id)}
          className="shrink-0 rounded-2xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-900 hover:bg-slate-900 hover:text-white"
        >
          Kararı Aç
        </button>
      </div>
    </article>
  );
}

function getVisiblePages(currentPage, totalPages) {
  if (totalPages <= 4) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }

  const firstPage = Math.min(currentPage, Math.max(1, totalPages - 3));
  const pages = [
    firstPage,
    firstPage + 1,
    firstPage + 2,
  ].filter((page) => page <= totalPages);

  if (!pages.includes(totalPages)) {
    if (totalPages - pages[pages.length - 1] > 1) {
      pages.push("ellipsis");
    }
    pages.push(totalPages);
  }

  return pages;
}

function ResultsList({ response, onOpen, currentPage, onPageChange }) {
  if (!response) return null;

  const results = response.results || [];
  const totalPages = Math.max(1, Math.ceil(results.length / RESULTS_PER_PAGE));
  const safePage = Math.min(currentPage, totalPages);
  const startIndex = (safePage - 1) * RESULTS_PER_PAGE;
  const pageResults = results.slice(startIndex, startIndex + RESULTS_PER_PAGE);
  const visiblePages = getVisiblePages(safePage, totalPages);

  return (
    <section className="mx-auto max-w-6xl px-6 pb-16">
      <div className="mb-5 flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
        <div>
          <h2 className="logo-font text-2xl font-bold text-[#101828]">
            Arama Sonuçları
          </h2>

          <p className="mt-1 text-slate-500">
            “{response.query}” için {results.length} sonuç bulundu.
            {results.length > 0 &&
              ` ${startIndex + 1}-${Math.min(startIndex + RESULTS_PER_PAGE, results.length)} arası gösteriliyor.`}
          </p>
        </div>
      </div>

      {results.length === 0 ? (
        <div className="rounded-3xl border border-slate-200 bg-white p-6 text-slate-600">
          Bu arama için sonuç bulunamadı.
        </div>
      ) : (
        <>
          <div className="space-y-4">
            {pageResults.map((result) => (
              <ResultCard
                key={result.id}
                result={result}
                onOpen={onOpen}
                searchQuery={response.query}
              />
            ))}
          </div>

          {totalPages > 1 && (
            <div className="mt-8 flex flex-wrap items-center justify-center gap-2">
              {visiblePages.map((page, index) =>
                page === "ellipsis" ? (
                  <span
                    key={`ellipsis-${index}`}
                    className="flex h-10 min-w-10 items-center justify-center px-1 text-sm font-semibold text-slate-500"
                  >
                    ...
                  </span>
                ) : (
                  <button
                    key={page}
                    onClick={() => onPageChange(page)}
                    className={`h-10 min-w-10 rounded-xl border px-3 text-sm font-semibold transition ${
                      page === safePage
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-200 bg-white text-slate-700 hover:border-slate-900"
                    }`}
                  >
                    {page}
                  </button>
                )
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}

function SummaryItem({ title, status, children }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        {title}
      </p>
      <p className="mt-1 text-sm font-bold text-slate-950">
        {status || "Tespit edilemedi"}
      </p>
      <p className="mt-2 text-sm leading-6 text-slate-700">
        {children || "Bu bilgi karar metninden otomatik olarak çıkarılamadı."}
      </p>
    </div>
  );
}

function ProceduralSummaryBox({ summary }) {
  if (!summary) return null;

  return (
    <div className="mt-6 rounded-3xl border border-slate-200 bg-slate-50 p-5">
      <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-700">
        <FileText size={18} /> {summary.title || "Yargılama Özeti"}
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <SummaryItem
          title="İlk Derece Mahkemesi"
          status={summary.first_instance?.status}
        >
          {summary.first_instance?.summary}
        </SummaryItem>

        <SummaryItem
          title="İstinaf"
          status={summary.appeal?.status}
        >
          {summary.appeal?.summary}
        </SummaryItem>

        <SummaryItem
          title="İhtiyaç Samimiyeti"
          status={summary.need_sincerity?.status}
        >
          {summary.need_sincerity?.summary}
        </SummaryItem>

        <SummaryItem
          title="Yargıtay Gerekçesi"
          status={summary.supreme_court?.result || summary.supreme_court?.status}
        >
          {summary.supreme_court?.reason}
        </SummaryItem>
      </div>
    </div>
  );
}

function DetailPage({ caseDetail, onBack, searchQuery }) {
  const [textMode, setTextMode] = useState("raw");

  const visibleText = useMemo(() => {
    if (!caseDetail) return "";
    if (textMode === "summary") return "";
    return textMode === "raw"
      ? caseDetail.raw_text || ""
      : caseDetail.cleaned_text || "";
  }, [caseDetail, textMode]);

  if (!caseDetail) return null;

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <button
        onClick={onBack}
        className="mb-6 inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100"
      >
        <ArrowLeft size={17} /> Sonuçlara Dön
      </button>

      <section className="rounded-3xl border border-slate-200 bg-white p-7 shadow-lg shadow-slate-200/70">
        <div className="flex flex-col gap-5 md:flex-row md:items-start md:justify-between">
          <div>
            <div className="mb-3 flex flex-wrap gap-2">
              <span className="rounded-full bg-slate-900 px-3 py-1 text-xs font-semibold text-white">
                {searchQuery || caseDetail.topic || "Yargıtay Kararı"}
              </span>
{(caseDetail.relevant_keywords || [])
  .filter((keyword) => keyword && keyword !== caseDetail.topic && keyword !== searchQuery)
  .map((keyword) => (
    <span
      key={keyword}
      className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600"
    >
      {keyword}
    </span>
  ))}
            </div>

            <h2 className="text-3xl font-bold tracking-tight text-slate-950">
              {caseDetail.case_number}
            </h2>

            <div className="mt-4 flex flex-wrap gap-4 text-sm text-slate-500">
              <span className="flex items-center gap-1.5">
                <Building2 size={16} /> {caseDetail.court_name}
              </span>

              <span className="flex items-center gap-1.5">
                <Calendar size={16} /> {caseDetail.date || "-"}
              </span>
            </div>
          </div>

          <div className="flex rounded-2xl bg-slate-100 p-1">
            <button
              onClick={() => setTextMode("raw")}
              className={`rounded-xl px-3 py-2 text-sm font-semibold transition md:px-4 ${
                textMode === "raw"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-500"
              }`}
            >
              Raw Text
            </button>

            <button
              onClick={() => setTextMode("summary")}
              className={`rounded-xl px-3 py-2 text-sm font-semibold transition md:px-4 ${
                textMode === "summary"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-500"
              }`}
            >
              Özet
            </button>

            <button
              onClick={() => setTextMode("cleaned")}
              className={`rounded-xl px-3 py-2 text-sm font-semibold transition md:px-4 ${
                textMode === "cleaned"
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-500"
              }`}
            >
              Cleaned Text
            </button>
          </div>
        </div>

        <div className="mt-8 rounded-3xl border border-slate-200 bg-slate-50 p-6">
          <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-600">
            <FileText size={18} /> {textMode === "summary" ? "Özet" : "Karar Metni"}
          </div>

          {textMode === "summary" ? (
            <ProceduralSummaryBox summary={caseDetail.procedural_summary} />
          ) : (
            <pre className="whitespace-pre-wrap font-sans text-sm leading-7 text-slate-800">
              {visibleText || "Bu karar için metin bulunamadı."}
            </pre>
          )}

          <div className={`mt-6 rounded-2xl border px-5 py-4 ${outcomeTone(caseDetail.outcome)}`}>
            <p className="text-xs font-semibold uppercase tracking-wide">
              Karar Sonucu
            </p>
            <p className="mt-1 text-lg font-bold">
              {caseDetail.outcome_label || "Tespit edilemedi"}
            </p>
          </div>

        </div>
      </section>
    </main>
  );
}

export default function JustitayFrontend() {
  const [query, setQuery] = useState(
    ""
  );
  const [searchResponse, setSearchResponse] = useState(null);
  const [selectedCase, setSelectedCase] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [error, setError] = useState(null);
  const [loadingSearch, setLoadingSearch] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);

  async function handleSearch() {
    const trimmedQuery = query.trim();

    if (!trimmedQuery) {
      setError({
        error: "Arama boş olamaz",
        message: "Lütfen aramak istediğin kavramı yaz.",
        code: 400,
      });
      return;
    }

    setError(null);
    setSelectedCase(null);
    setCurrentPage(1);
    setLoadingSearch(true);

    try {
      const response = await fetch(`${API_BASE_URL}search`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          query: trimmedQuery,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw data;
      }

      const normalizedResults = (data.results || []).map(normalizeSearchResult);

      setSearchResponse({
        query: data.query || trimmedQuery,
        total_results: data.total_results || normalizedResults.length,
        results: normalizedResults,
      });
    } catch (err) {
      setSearchResponse(null);
      setError({
        error: err.error || "Arama hatası",
        message:
          err.message ||
          "Backend arama isteği başarısız oldu. Backend çalışıyor mu kontrol et.",
        code: err.code || 500,
      });
    } finally {
      setLoadingSearch(false);
    }
  }

  async function handleOpenCase(id) {
    setError(null);
    setLoadingDetail(true);

    try {
      const response = await fetch(`${API_BASE_URL}cases/${id}`);
      const data = await response.json();

      if (!response.ok) {
        throw data;
      }

      setSelectedCase(data);
    } catch (err) {
      setSelectedCase(null);
      setError({
        error: err.error || "Detay hatası",
        message:
          err.message ||
          "Karar detayları getirilemedi. Detail endpoint çalışıyor mu kontrol et.",
        code: err.code || 500,
      });
    } finally {
      setLoadingDetail(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#F7F2E8] text-[#1E293B]">
      <Header />

      {selectedCase ? (
        <DetailPage
          caseDetail={selectedCase}
          onBack={() => setSelectedCase(null)}
          searchQuery={searchResponse?.query}
        />
      ) : (
        <>
          <SearchHero
            query={query}
            setQuery={setQuery}
            onSearch={handleSearch}
            loading={loadingSearch}
          />

          <div className="mx-auto max-w-6xl px-6">
            <ErrorBox error={error} />

            {loadingDetail && (
              <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 text-slate-600 shadow-sm">
                Karar detayı getiriliyor...
              </div>
            )}
          </div>

          <ResultsList
            response={searchResponse}
            onOpen={handleOpenCase}
            currentPage={currentPage}
            onPageChange={setCurrentPage}
          />
        </>
      )}
    </div>
  );
}
