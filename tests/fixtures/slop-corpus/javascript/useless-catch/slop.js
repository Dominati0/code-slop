export async function fetchUser(api, id) {
  try {
    const response = await api.get(`/users/${id}`);
    return response.data;
  } catch (error) {
    throw error;
  }
}

export function parseSettings(text) {
  try {
    return JSON.parse(text);
  } catch (e) {
    throw e;
  } finally {
    console.log("Parsing complete");
  }
}
