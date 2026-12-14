async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`${url}: HTTP ${response.status}`);
  }
  return response.json();
}

export function fetchUser(id) {
  return getJson(`/api/users/${id}`);
}

export function fetchOrders(userId) {
  return getJson(`/api/users/${userId}/orders`);
}
