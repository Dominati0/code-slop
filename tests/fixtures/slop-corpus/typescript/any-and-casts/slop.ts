export function getUserEmails(response: any): string[] {
  const data: any = response as any;
  const users: any[] = data.users as any[];
  const emails: string[] = [];
  for (let i = 0; i < users.length; i++) {
    const user: any = users[i];
    if (user.email !== null && user.email !== undefined && user.email !== "") {
      emails.push(user.email as string);
    }
  }
  return emails;
}
