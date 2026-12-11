interface Api {
  get(path: string): Promise<unknown>;
}

export async function loadDashboard(api: Api, ids: string[]): Promise<unknown[]> {
  return Promise.all(ids.map((id) => api.get(`/widgets/${id}`)));
}
