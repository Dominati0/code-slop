export function attachAuthors(posts, authors) {
  const byId = new Map(authors.map((a) => [a.id, a]));
  return posts.map((post) => ({ ...post, author: byId.get(post.authorId) }));
}
