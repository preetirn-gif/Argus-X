import { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText, Loader2, Trash2 } from "lucide-react";
import { api } from "../api/client";
import type { ReportRecord, VideoRecord } from "../types/api";

export function ReportsPage() {
  const [videos, setVideos] = useState<VideoRecord[]>([]);
  const [reports, setReports] = useState<ReportRecord[]>([]);
  const [selectedVideoId, setSelectedVideoId] = useState<number | "">("");
  const [reportFormat, setReportFormat] = useState<"pdf" | "csv">("pdf");
  const [customTitle, setCustomTitle] = useState("");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedReport, setExpandedReport] = useState<ReportRecord | null>(null);

  const loadAll = async () => {
    try {
      const [vRes, rRes] = await Promise.all([api.listVideos(), api.listReports()]);
      const processedVideos = vRes.videos.filter((v) => v.latest_session_id !== null);
      setVideos(processedVideos);
      setReports(rRes.reports);
      if (processedVideos.length > 0 && selectedVideoId === "") {
        setSelectedVideoId(processedVideos[0].id);
      }
      if (rRes.reports.length > 0 && !expandedReport) {
        setExpandedReport(rRes.reports[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleGenerate = async () => {
    if (!selectedVideoId) return;
    setGenerating(true);
    setError(null);
    try {
      const created = await api.generateReport({
        video_id: Number(selectedVideoId),
        report_format: reportFormat,
        title: customTitle.trim() || undefined,
      });
      setCustomTitle("");
      await loadAll();
      setExpandedReport(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report");
    } finally {
      setGenerating(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteReport(id);
      if (expandedReport?.id === id) setExpandedReport(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete report");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-white">Analytical Report Center</h2>
        <p className="mt-1 text-sm text-slate-400">
          Export full tracking histories, Re-ID evidence, and performance metrics in PDF and CSV formats.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/15 p-3.5 text-sm text-rose-200">
          {error}
        </div>
      )}

      {/* Generator Card */}
      <div className="argus-card p-5">
        <h3 className="mb-4 text-base font-semibold text-white">Generate New Report</h3>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="mb-1.5 block text-xs font-medium text-slate-400">
              Processed Video
            </label>
            <select
              value={selectedVideoId}
              onChange={(e) => setSelectedVideoId(e.target.value ? Number(e.target.value) : "")}
              className="argus-input"
            >
              {videos.length === 0 && <option value="">No processed videos available</option>}
              {videos.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.original_filename} (Session #{v.latest_session_id})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-400">Format</label>
            <select
              value={reportFormat}
              onChange={(e) => setReportFormat(e.target.value as "pdf" | "csv")}
              className="argus-input"
            >
              <option value="pdf">PDF Document (.pdf)</option>
              <option value="csv">CSV Dataset (.csv)</option>
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-400">
              Custom Title (Optional)
            </label>
            <input
              type="text"
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              placeholder="e.g. Gate Camera Audit"
              className="argus-input"
            />
          </div>
        </div>

        <div className="mt-4">
          <button
            onClick={handleGenerate}
            disabled={generating || !selectedVideoId}
            className="argus-btn-primary"
          >
            {generating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Generating...
              </>
            ) : (
              <>
                <FileText className="h-4 w-4" /> Generate {reportFormat.toUpperCase()} Report
              </>
            )}
          </button>
        </div>
      </div>

      {/* Reports List & Inline Preview */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="argus-card p-5 lg:col-span-7">
          <h3 className="mb-3 text-base font-semibold text-white">
            Generated Reports ({reports.length})
          </h3>

          {reports.length === 0 ? (
            <p className="rounded-xl border border-dashed border-sky-400/15 bg-[#070d1c] p-8 text-center text-xs text-slate-500">
              No reports generated yet. Process a video and click Generate above.
            </p>
          ) : (
            <div className="space-y-2.5">
              {reports.map((r) => (
                <div
                  key={r.id}
                  onClick={() => setExpandedReport(r)}
                  className={`flex cursor-pointer items-center justify-between gap-3 rounded-xl border p-3.5 transition ${
                    expandedReport?.id === r.id
                      ? "border-cyan-400/50 bg-blue-600/15"
                      : "border-sky-400/15 bg-[#070d1c] hover:border-sky-400/35"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    {r.report_format === "csv" ? (
                      <FileSpreadsheet className="h-5 w-5 text-emerald-400" />
                    ) : (
                      <FileText className="h-5 w-5 text-cyan-400" />
                    )}
                    <div>
                      <div className="text-sm font-semibold text-white">{r.title}</div>
                      <div className="font-mono text-[11px] text-slate-400">
                        {r.report_format.toUpperCase()} · Session #{r.session_id} ·{" "}
                        {new Date(r.created_at).toLocaleString()}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <a
                      href={api.reportDownloadUrl(r.id)}
                      onClick={(e) => e.stopPropagation()}
                      className="argus-btn-secondary px-3 py-1.5 text-xs"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </a>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(r.id);
                      }}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-500/20 hover:text-rose-300"
                      title="Delete report"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="argus-card p-5 lg:col-span-5">
          <h3 className="mb-3 text-base font-semibold text-white">Report Summary Preview</h3>
          {expandedReport?.summary?.session ? (
            <div className="space-y-4 text-xs">
              <div className="rounded-xl border border-sky-400/15 bg-[#070d1c] p-3.5">
                <div className="mb-2 font-semibold text-cyan-300">Video Metadata</div>
                <div className="grid grid-cols-2 gap-1.5 font-mono text-[11px] text-slate-300">
                  <span>File: {expandedReport.summary.video?.filename}</span>
                  <span>Res: {expandedReport.summary.video?.resolution}</span>
                  <span>FPS: {expandedReport.summary.video?.fps}</span>
                  <span>Duration: {expandedReport.summary.video?.duration_sec}s</span>
                </div>
              </div>

              <div className="rounded-xl border border-sky-400/15 bg-[#070d1c] p-3.5">
                <div className="mb-2 font-semibold text-cyan-300">Tracking &amp; Re-ID Metrics</div>
                <div className="grid grid-cols-2 gap-1.5 font-mono text-[11px] text-slate-300">
                  <span>Model: {expandedReport.summary.session.model_name}</span>
                  <span>Speed: {expandedReport.summary.session.avg_fps} FPS</span>
                  <span>Total Tracks: {expandedReport.summary.session.total_tracks}</span>
                  <span>Recovered: {expandedReport.summary.session.recovered_tracks}</span>
                  <span>Uncertain: {expandedReport.summary.session.uncertain_tracks}</span>
                  <span>
                    Avg Conf: {(expandedReport.summary.session.avg_confidence * 100).toFixed(1)}%
                  </span>
                </div>
              </div>

              <a
                href={api.reportDownloadUrl(expandedReport.id)}
                className="argus-btn-primary w-full"
              >
                <Download className="h-4 w-4" />
                Download {expandedReport.report_format.toUpperCase()} File
              </a>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a generated report to preview its metrics.</p>
          )}
        </div>
      </div>
    </div>
  );
}
