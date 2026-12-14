export async function fetchUser(id) {
  try {
    const response = await fetch(`/api/users/${id}`);
    const user = await response.json();
    return user;
  } catch (error) {
    console.error("Error fetching user:", error);
    return null;
  }
}

export async function fetchOrders(userId) {
  try {
    const response = await fetch(`/api/users/${userId}/orders`);
    return await response.json();
  } catch (error) {
    console.error("Error fetching orders:", error);
    return [];
  }
}
