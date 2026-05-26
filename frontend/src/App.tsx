import {
  BarChart3,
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

export function App() {
  const [publishedAssets, setPublishedAssets] = useState<VideoAsset[]>([]);
  const [rawAssets, setRawAssets] = useState<VideoAsset[]>([]);
  const [styleProfiles, setStyleProfiles] = useState<StyleProfile[]>([]);
  const [editVersions, setEditVersions] = useState<EditVersion[]>([]);
  const [performanceRecords, setPerformanceRecords] = useState<PerformanceRecord[]>([]);
  const [reports, setReports] = useState<OptimizationReport[]>([]);
  const [selectedPublishedIds, setSelectedPublishedIds] = useState<Set<string>>(new Set());
  const [selectedProfileId, setSelectedProfileId] = useState("");
  const [selectedRawId, setSelectedRawId] = useState("");
  const [goal, setGoal] = useState("带货");
  const [status, setStatus] = useState("准备就绪");
  const [busy, setBusy] = useState(false);

  const latestProfileId = useMemo(
    () => selectedProfileId || styleProfiles[0]?.id || "",
    [selectedProfileId, styleProfiles]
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
    setSelectedRawId((current) => current || raw[0]?.id || "");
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
    setSelectedPublishedIds((current) => {
      const next = new Set(current);
      if (next.has(assetId)) {
        next.delete(assetId);
      } else {
        next.add(assetId);
      }
      return next;
    });
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <h1>VideoCut</h1>
          <p>AI 短视频生产与数据优化控制台</p>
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

      <section className="grid">
        <Panel icon={<Upload size={18} />} title="历史视频">
          <label className="upload-box">
            <FileUp size={18} />
            上传已发布视频
            <input accept="video/*" type="file" onChange={(event) => handleUpload(event, "published")} />
          </label>
          <AssetList
            assets={publishedAssets}
            selectedIds={selectedPublishedIds}
            onToggle={togglePublished}
          />
          <button
            disabled={busy || selectedPublishedIds.size === 0}
            onClick={() =>
              runTask("分析历史视频", async () => {
                for (const assetId of selectedPublishedIds) {
                  await analyzePublished(assetId);
                }
              })
            }
          >
            <Wand2 size={16} />
            分析选中视频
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
            生成风格画像
          </button>
          <ArtifactList
            emptyText="暂无风格画像"
            items={styleProfiles.slice(0, 3).map((profile) => ({
              id: profile.id,
              label: profile.id,
              href: styleProfileDownloadUrl(profile.id),
              action: "画像"
            }))}
          />
        </Panel>

        <Panel icon={<Film size={18} />} title="原始素材">
          <label className="upload-box">
            <FileUp size={18} />
            上传主播素材
            <input accept="video/*" type="file" onChange={(event) => handleUpload(event, "raw")} />
          </label>
          <select value={selectedRawId} onChange={(event) => setSelectedRawId(event.target.value)}>
            <option value="">选择原始素材</option>
            {rawAssets.map((asset) => (
              <option key={asset.id} value={asset.id}>
                {asset.original_filename}
              </option>
            ))}
          </select>
          <button
            disabled={busy || !selectedRawId}
            onClick={() =>
              runTask("分析原始素材", async () => {
                await analyzeRaw(selectedRawId);
              })
            }
          >
            <Scissors size={16} />
            生成片段清单
          </button>
          <AssetList assets={rawAssets} selectedIds={new Set<string>()} />
        </Panel>

        <Panel icon={<Scissors size={18} />} title="剪辑方案">
          <select value={selectedProfileId} onChange={(event) => setSelectedProfileId(event.target.value)}>
            <option value="">选择风格画像</option>
            {styleProfiles.map((profile) => (
              <option key={profile.id} value={profile.id}>
                {profile.id}
              </option>
            ))}
          </select>
          <input value={goal} onChange={(event) => setGoal(event.target.value)} />
          <button
            disabled={busy || !latestProfileId || !selectedRawId}
            onClick={() =>
              runTask("生成剪辑方案", async () => {
                await createEditVersions(latestProfileId, selectedRawId, goal);
              })
            }
          >
            <Wand2 size={16} />
            生成 3 个方案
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

        <Panel icon={<BarChart3 size={18} />} title="数据复盘">
          <label className="upload-box">
            <FileUp size={18} />
            导入表现数据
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
          <MetricRow label="表现记录" value={performanceRecords.length.toString()} />
          <MetricRow label="优化报告" value={reports.length.toString()} />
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

function Panel(props: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <section className="panel">
      <h2>
        {props.icon}
        {props.title}
      </h2>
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
          <small>{version.status}</small>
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
