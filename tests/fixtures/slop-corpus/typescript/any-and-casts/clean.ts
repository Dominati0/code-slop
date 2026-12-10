interface User {
  email?: string | null;
}

export function getUserEmails(response: { users: User[] }): string[] {
  return response.users.flatMap((user) => (user.email ? [user.email] : []));
}
