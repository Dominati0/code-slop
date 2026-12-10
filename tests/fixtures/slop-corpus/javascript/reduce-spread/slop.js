export function indexById(users) {
  return users.reduce((acc, user) => ({ ...acc, [user.id]: user }), {});
}

export function collectNames(users) {
  return users.reduce((names, user) => [...names, user.name], []);
}
