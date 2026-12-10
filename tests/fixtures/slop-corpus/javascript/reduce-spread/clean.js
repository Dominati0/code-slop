export function indexById(users) {
  return Object.fromEntries(users.map((user) => [user.id, user]));
}

export function collectNames(users) {
  return users.map((user) => user.name);
}
