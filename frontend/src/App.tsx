import {
  BarChart3,
  CheckCircle2,
  Download,
  FileUp,
  Film,
  Play,
  RefreshCcw,
  Save,
  Scissors,
  Upload,
  Wand2
} from "lucide-react";
import { ChangeEvent, useEffect, useMemo, useState } from "react";

import {
  AssetType,
  EditVersion,
  OptimizationReport,
  PerformanceRecord,
  StyleProfile,
  VideoAsset,
  analyzePublished,
  analyzeRaw,
  assetDownloadUrl,
  createEditVersions,
  createOptimizationReport,
  createStyleProfile,
  editPlanDownloadUrl,
  importPerformance,
  listAssets,
  listEditVersions,
  listOptimizationReports,
  listPerformance,
  listStyleProfiles,
  optimizationReportDownloadUrl,
  renderEditVersion,
  renderedVideoDownloadUrl,
  styleProfileDownloadUrl,
  uploadAsset
} from "./api";

function formatSize(bytes: number): string {
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatTime(value: string): string {
  return new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  });
}

export function App() {
  const [publishedAssets, setPublishedAssets] = useState<VideoAsset[]>([]);
  const [rawAssets, setRawAssets] = useState<VideoAsset[]>([]);
  const [styleProfiles, setStyleProfiles] = useState<StyleProfile[]>([]);
  const [editVersions, setEditVersions] = useState<EditVersion[]>([]);
  const [performanceRecords, setPerformanceRecords] = useState<PerformanceRecord[]>([]);
  const [reports, setReports] = useState<OptimizationReport[]>([]);
  const [selectedPublishedIds, setSelectedPublishedIds] = useState<Set<string>>(new Set());
  const [selectedProfileId, setSelectedProfileId] = useState("");
  const [selectedRawIds, setSelectedRawIds] = useState<Set<string>>(new Set());
  const [goal, setGoal] = useState("带货");
  const [status, setStatus] = useState("准备就绪");
  const [busy, setBusy] = useState(false);

  const latestProfileId = useMemo(
    () => selectedProfileId || styleProfiles[0]?.id || "",
    [selectedProfileId, styleProfiles]
  );
  const selectedRawIdList = useMemo(() => Array.from(selectedRawIds), [selectedRawIds]);
  const latestRenderedVersion = useMemo(
    () => editVersions.find((version) => version.status === "rendered"),
    [editVersions]
  );

  async function refreshAll(): Promise<void> {
    const [published, raw, profiles, versions, performance, optimizationReports] =
      await Promise.all([
        listAssets("published"),
        listAssets("raw"),
        listStyleProfiles(),
        listEditVersions(),
        listPerformance(),
        listOptimizationReports()
      ]);
    setPublishedAssets(published);
    setRawAssets(raw);
    setStyleProfiles(profiles);
    setEditVersions(versions);
    setPerformanceRecords(performance);
    setReports(optimizationReports);
    setSelectedProfileId((current) => current || profiles[0]?.id || "");
    setSelectedRawIds((current) => current);
  }

  useEffect(() => {
    refreshAll().catch((error: Error) => setStatus(error.message));
  }, []);

  async function runTask(label: string, task: () => Promise<void>): Promise<void> {
    setBusy(true);
    setStatus(`${label}中`);
    try {
      await task();
      await refreshAll();
      setStatus(`${label}完成`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "操作失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleUpload(event: ChangeEvent<HTMLInputElement>, type: AssetType): Promise<void> {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    await runTask("上传", async () => {
      await uploadAsset(file, type);
    });
    event.target.value = "";
  }

  function togglePublished(assetId: string): void {
    setSelectedPublishedIds((current) => toggleSetValue(current, assetId));
  }

  function toggleRaw(assetId: string): void {
    setSelectedRawIds((current) => toggleSetValue(current, assetId));
  }

  function toggleSetValue(current: Set<string>, value: string): Set<string> {
    const next = new Set(current);
    if (next.has(value)) {
      next.delete(value);
    } else {
      next.add(value);
    }
    return next;
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <h1>VideoCut</h1>
          <p>短视频分析、混剪、渲染、复盘</p>
        </div>
        <button className="icon-button" disabled={busy} onClick={() => runTask("刷新", refreshAll)}>
          <RefreshCcw size={18} />
          刷新
        </button>
      </header>

      <section className="status-row">
        <span className={busy ? "dot busy" : "dot"} />
        <span>{status}</span>
      </section>

      <section className="overview">
        <StepState index="1" label="风格画像" ready={styleProfiles.length > 0} />
        <StepState index="2" label="素材片段" ready={selectedRawIds.size > 0} />
        <StepState index="3" label="剪辑方案" ready={editVersions.length > 0} />
        <StepState index="4" label="成片下载" ready={Boolean(latestRenderedVersion)} />
      </section>

      <section className="workflow">
        <Panel
          action={
            <label className="upload-button">
              <FileUp size={16} />
              上传
              <input
                accept="video/*"
                type="file"
                onChange={(event) => handleUpload(event, "published")}
              />
            </label>
          }
          icon={<Upload size={18} />}
          meta={`${selectedPublishedIds.size} 已选 / ${publishedAssets.length} 已上传`}
          step="1"
          title="历史视频"
        >
          <AssetList
            assets={publishedAssets}
            selectedIds={selectedPublishedIds}
            onToggle={togglePublished}
          />
          <div className="button-row">
            <button
              disabled={busy || selectedPublishedIds.size === 0}
              onClick={() =>
              runTask("分析历史视频", async () => {
                for (const assetId of selectedPublishedIds) {
                  const analysis = await analyzePublished(assetId);
                  if (analysis.status === "failed") {
                    throw new Error(analysis.error_message || "历史视频分析失败");
                  }
                }
              })
            }
            >
              <Wand2 size={16} />
              分析
            </button>
            <button
              disabled={busy || selectedPublishedIds.size === 0}
              onClick={() =>
                runTask("生成风格画像", async () => {
                  await createStyleProfile(Array.from(selectedPublishedIds));
                })
              }
            >
              <BarChart3 size={16} />
              生成画像
            </button>
          </div>
          <ArtifactList
            emptyText="暂无画像"
            items={styleProfiles.slice(0, 5).map((profile) => ({
              id: profile.id,
              label: `${formatTime(profile.created_at)} · ${sourceLabel(profile.generated_by)}`,
              href: styleProfileDownloadUrl(profile.id),
              action: "下载"
            }))}
          />
        </Panel>

        <Panel
          action={
            <label className="upload-button">
              <FileUp size={16} />
              上传
              <input accept="video/*" type="file" onChange={(event) => handleUpload(event, "raw")} />
            </label>
          }
          icon={<Film size={18} />}
          meta={`${selectedRawIds.size} 已选 / ${rawAssets.length} 已上传`}
          step="2"
          title="原始素材"
        >
          <AssetList assets={rawAssets} selectedIds={selectedRawIds} onToggle={toggleRaw} />
          <button
            className="wide-button"
            disabled={busy || selectedRawIds.size === 0}
            onClick={() =>
              runTask("分析选中素材", async () => {
                for (const assetId of selectedRawIds) {
                  await analyzeRaw(assetId);
                }
              })
            }
          >
            <Scissors size={16} />
            生成片段清单
          </button>
        </Panel>

        <Panel
          icon={<Scissors size={18} />}
          meta={`${editVersions.length} 个方案`}
          step="3"
          title="剪辑与渲染"
        >
          <div className="field-stack">
            <label>
              风格画像
              <select
                value={selectedProfileId}
                onChange={(event) => setSelectedProfileId(event.target.value)}
              >
                <option value="">使用最新画像</option>
                {styleProfiles.map((profile) => (
                  <option key={profile.id} value={profile.id}>
                    {formatTime(profile.created_at)} · {sourceLabel(profile.generated_by)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              目标
              <input value={goal} onChange={(event) => setGoal(event.target.value)} />
            </label>
          </div>
          <button
            className="wide-button"
            disabled={busy || !latestProfileId || selectedRawIds.size === 0}
            onClick={() =>
              runTask("生成剪辑方案", async () => {
                await createEditVersions(latestProfileId, selectedRawIdList, goal);
              })
            }
          >
            <Wand2 size={16} />
            生成 3 个混剪方案
          </button>
          <VersionList
            versions={editVersions}
            onRender={(versionId) =>
              runTask("渲染视频", async () => {
                await renderEditVersion(versionId);
              })
            }
          />
        </Panel>

        <Panel
          icon={<BarChart3 size={18} />}
          meta={`${performanceRecords.length} 条数据 / ${reports.length} 份报告`}
          step="4"
          title="下载与复盘"
        >
          {latestRenderedVersion ? (
            <a
              className="primary-download"
              download
              href={renderedVideoDownloadUrl(latestRenderedVersion.id)}
            >
              <Download size={18} />
              下载最新成片
            </a>
          ) : (
            <div className="empty-state">暂无已渲染成片</div>
          )}
          <label className="upload-button secondary-upload">
            <FileUp size={16} />
            导入数据
            <input
              accept=".csv,.xlsx,.xlsm"
              type="file"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (!file) {
                  return;
                }
                runTask("导入表现数据", async () => {
                  await importPerformance(file);
                });
                event.target.value = "";
              }}
            />
          </label>
          <button
            className="wide-button"
            disabled={busy || !latestProfileId}
            onClick={() =>
              runTask("生成优化报告", async () => {
                await createOptimizationReport(latestProfileId);
              })
            }
          >
            <Play size={16} />
            生成优化报告
          </button>
          <ArtifactList
            emptyText="暂无优化报告"
            items={reports.slice(0, 4).map((report) => ({
              id: report.id,
              label: report.id,
              href: optimizationReportDownloadUrl(report.id),
              action: "报告"
            }))}
          />
        </Panel>
      </section>
    </main>
  );
}

function StepState(props: { index: string; label: string; ready: boolean }) {
  return (
    <div className={props.ready ? "step-state ready" : "step-state"}>
      <span>{props.ready ? <CheckCircle2 size={16} /> : props.index}</span>
      <strong>{props.label}</strong>
    </div>
  );
}

function Panel(props: {
  action?: React.ReactNode;
  icon: React.ReactNode;
  meta: string;
  step: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <span className="step-chip">{props.step}</span>
          <h2>
            {props.icon}
            {props.title}
          </h2>
          <p>{props.meta}</p>
        </div>
        {props.action}
      </div>
      {props.children}
    </section>
  );
}

function AssetList(props: {
  assets: VideoAsset[];
  selectedIds: Set<string>;
  onToggle?: (assetId: string) => void;
}) {
  return (
    <div className="list">
      {props.assets.map((asset) => (
        <label className="list-item" key={asset.id}>
          <input
            checked={props.selectedIds.has(asset.id)}
            disabled={!props.onToggle}
            type="checkbox"
            onChange={() => props.onToggle?.(asset.id)}
          />
          <span>{asset.original_filename}</span>
          <small>{formatSize(asset.file_size)}</small>
          <a
            className="download-link compact"
            href={assetDownloadUrl(asset.id)}
            download
            title="下载原始文件"
          >
            <Save size={14} />
          </a>
        </label>
      ))}
      {props.assets.length === 0 ? <div className="empty">暂无视频</div> : null}
    </div>
  );
}

function VersionList(props: {
  versions: EditVersion[];
  onRender: (versionId: string) => void;
}) {
  return (
    <div className="list">
      {props.versions.slice(0, 6).map((version) => (
        <div className="list-item" key={version.id}>
          <span>{version.id}</span>
          <small>
            {version.status} · {sourceLabel(version.generated_by)}
          </small>
          <button disabled={version.status === "rendered"} onClick={() => props.onRender(version.id)}>
            渲染
          </button>
          <a
            className="download-link"
            href={editPlanDownloadUrl(version.id)}
            download
            title="下载剪辑计划 JSON"
          >
            计划
          </a>
          {version.status === "rendered" ? (
            <a
              className="download-link"
              href={renderedVideoDownloadUrl(version.id)}
              download
              title="下载剪辑后的视频"
            >
              <Save size={15} />
              下载
            </a>
          ) : null}
        </div>
      ))}
      {props.versions.length === 0 ? <div className="empty">暂无方案</div> : null}
    </div>
  );
}

function ArtifactList(props: {
  emptyText: string;
  items: Array<{ id: string; label: string; href: string; action: string }>;
}) {
  return (
    <div className="list compact-list">
      {props.items.map((item) => (
        <div className="list-item artifact-item" key={item.id}>
          <span>{item.label}</span>
          <a className="download-link" href={item.href} download>
            <Save size={14} />
            {item.action}
          </a>
        </div>
      ))}
      {props.items.length === 0 ? <div className="empty">{props.emptyText}</div> : null}
    </div>
  );
}

function MetricRow(props: { label: string; value: string }) {
  return (
    <div className="metric-row">
      <span>{props.label}</span>
      <strong>{props.value}</strong>
    </div>
  );
}

function sourceLabel(source: string): string {
  if (source === "llm") {
    return "LLM";
  }
  if (source === "rule_based") {
    return "规则";
  }
  return source || "未知";
}
