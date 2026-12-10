// Typed client for the Code Slop API. The web app talks only to /api; the Vite
// dev server (and the production reverse proxy) forwards it to FastAPI.

export interface Health {
  status: string;
  api_version: string;
  engine_version: string;
  supported_languages: string[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function getHealth(fetchImpl: typeof fetch = fetch): Promise<Health> {
  let response: Response;
  try {
    response = await fetchImpl("/api/v1/health");
  } catch {
    throw new ApiError("The Code Slop API is unreachable.");
  }
  if (!response.ok) {
    throw new ApiError(`The API answered with HTTP ${response.status}.`, response.status);
  }
  return (await response.json()) as Health;
}
