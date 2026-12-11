/**
 * Filters active users.
 * @param {Array} users - The array of users.
 * @returns {Array} The array of active users.
 */
export function getActiveUsers(users) {
  // Create an empty array to store active users
  const activeUsers = [];
  // Loop through each user
  for (const user of users) {
    // Check if the user is active
    if (user.active) {
      // Add the user to the active users array
      activeUsers.push(user);
    }
  }
  // Return the active users
  return activeUsers;
}
