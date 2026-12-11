export function canEdit(user, doc) {
  const isOwner = user.id === doc.ownerId ? true : false;
  const isAdmin = Boolean(user.role === "admin");
  if (isOwner || isAdmin) {
    return true;
  } else {
    return false;
  }
}
