export type AssetType = "published" | "raw";

export interface VideoAsset {
  id: string;
  type: AssetType;
  original_filename: string;
  file_path: string;
  file_size: number;
  created_at: string;
}

export interface StyleProfile {
  id: string;
  profile_json_path: string;
  created_at: string;
  generated_by: string;
}

export interface ClipSegment {
  id: string;
  video_asset_id: string;
  start_time: number;
  end_time: number;
  recommended_usage: string;
  score_source: string;
}

export interface VideoAnalysis {
  id: string;
  video_asset_id: string;
  status: "pending" | "completed" | "failed";
  analysis_json_path: string;
  error_message: string | null;
}

export interface EditVersion {
  id: string;
  style_profile_id: string;
  edit_plan_json_path: string;
  output_file_path: string | null;
  status: "planned" | "rendered" | "failed";
  created_at: string;
  generated_by: string;
}

export interface PerformanceRecord {
  id: string;
  edit_version_id: string;
  platform_video_id: string;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  completion_rate: number;
}

export interface OptimizationReport {
  id: string;
  style_profile_id: string;
  recommendations_json_path: string;
  created_at: string;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1${path}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(body.detail ?? "请求失败");
  }
  return response.json() as Promise<T>;
}

export async function uploadAsset(file: File, assetType: AssetType): Promise<VideoAsset> {
  const formData = new FormData();
  formData.append("file", file);
  return request<VideoAsset>(`/assets?asset_type=${assetType}`, {
    method: "POST",
    body: formData
  });
}

export async function listAssets(assetType?: AssetType): Promise<VideoAsset[]> {
  const query = assetType ? `?asset_type=${assetType}` : "";
  return request<VideoAsset[]>(`/assets${query}`);
}

export function assetDownloadUrl(assetId: string): string {
  return `/api/v1/assets/${assetId}/download`;
}

export async function analyzePublished(assetId: string): Promise<VideoAnalysis> {
  return request<VideoAnalysis>(`/analysis/published/${assetId}`, { method: "POST" });
}

export async function createStyleProfile(assetIds: string[]): Promise<StyleProfile> {
  return request<StyleProfile>("/style-profiles", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ video_asset_ids: assetIds })
  });
}

export async function listStyleProfiles(): Promise<StyleProfile[]> {
  return request<StyleProfile[]>("/style-profiles");
}

export function styleProfileDownloadUrl(profileId: string): string {
  return `/api/v1/style-profiles/${profileId}/download`;
}

export async function analyzeRaw(assetId: string): Promise<{ segments: ClipSegment[] }> {
  return request<{ segments: ClipSegment[] }>(`/clips/raw/${assetId}`, { method: "POST" });
}

export async function createEditVersions(
  styleProfileId: string,
  rawVideoAssetIds: string[],
  goal: string
): Promise<{ versions: EditVersion[] }> {
  return request<{ versions: EditVersion[] }>("/edit-versions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      style_profile_id: styleProfileId,
      raw_video_asset_ids: rawVideoAssetIds,
      goal
    })
  });
}

export async function listEditVersions(): Promise<EditVersion[]> {
  return request<EditVersion[]>("/edit-versions");
}

export async function renderEditVersion(versionId: string): Promise<EditVersion> {
  return request<EditVersion>(`/edit-versions/${versionId}/render`, { method: "POST" });
}

export function renderedVideoDownloadUrl(versionId: string): string {
  return `/api/v1/edit-versions/${versionId}/download`;
}

export function editPlanDownloadUrl(versionId: string): string {
  return `/api/v1/edit-versions/${versionId}/plan`;
}

export async function importPerformance(file: File): Promise<{ imported_count: number }> {
  const formData = new FormData();
  formData.append("file", file);
  return request<{ imported_count: number }>("/performance/import", {
    method: "POST",
    body: formData
  });
}

export async function listPerformance(): Promise<PerformanceRecord[]> {
  return request<PerformanceRecord[]>("/performance");
}

export async function createOptimizationReport(
  styleProfileId: string
): Promise<OptimizationReport> {
  return request<OptimizationReport>("/optimization-reports", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ style_profile_id: styleProfileId })
  });
}

export async function listOptimizationReports(): Promise<OptimizationReport[]> {
  return request<OptimizationReport[]>("/optimization-reports");
}

export function optimizationReportDownloadUrl(reportId: string): string {
  return `/api/v1/optimization-reports/${reportId}/download`;
}
