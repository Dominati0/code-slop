export async function fetchUser(api, id) {
  const response = await api.get(`/users/${id}`);
  return response.data;
}

export function parseSettings(text) {
  try {
    return JSON.parse(text);
  } finally {
    console.log("Parsing complete");
  }
}
