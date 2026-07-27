// Local dev talks straight to uvicorn; the Docker build sets
// VITE_API_BASE="" so requests go to the relative /api path and get
// reverse-proxied by Nginx to the backend container.
const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

/**
 * Request STL generation from the FastAPI backend.
 * Resolves to a Blob containing the binary STL.
 */
export async function generateVortex(params) {
  const response = await fetch(`${API_BASE}/api/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    let detail = `Backend responded with HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body.detail) detail = body.detail;
    } catch {
      /* non-JSON error body — keep the generic message */
    }
    throw new Error(detail);
  }

  return response.blob();
}

/**
 * Fetch schematic leading-edge vortex-pair marker positions for the Bio
 * Vortex tubercle overlay (illustrative, not a CFD result — see backend
 * /api/vortex_markers docstring). Resolves to an array of
 * { position, chordDir, spanDir }, empty outside bio_vortex mode / when
 * tubercles are off.
 */
export async function getVortexMarkers(params) {
  const response = await fetch(`${API_BASE}/api/vortex_markers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!response.ok) return [];
  const data = await response.json();
  return data.markers ?? [];
}

/**
 * Ask the design assistant. Sends chat history plus current design state;
 * resolves to { reply, params|null, mode|null }.
 */
export async function askAssistant(messages, mode, params, token) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers["X-Chat-Token"] = token;

  const response = await fetch(`${API_BASE}/api/assistant`, {
    method: "POST",
    headers,
    body: JSON.stringify({ messages, mode, params }),
  });

  if (!response.ok) {
    let detail = `Backend responded with HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body.detail) detail = body.detail;
    } catch {
      /* keep generic message */
    }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }

  return response.json();
}

/** Number of triangles in a binary STL buffer (84-byte header, 50 bytes per facet). */
export function stlTriangleCount(buffer) {
  if (!buffer || buffer.byteLength < 84) return 0;
  return Math.floor((buffer.byteLength - 84) / 50);
}
