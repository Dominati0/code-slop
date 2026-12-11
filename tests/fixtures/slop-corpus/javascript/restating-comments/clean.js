export function getActiveUsers(users) {
  return users.filter((user) => user.active);
}
