interface Api {
  get(path: string): Promise<unknown>;
}

export async function loadDashboard(api: Api, ids: string[]): Promise<unknown[]> {
  const results: unknown[] = [];
  for (const id of ids) {
    const widget = await api.get(`/widgets/${id}`);
    results.push(widget);
  }
  return results;
}
