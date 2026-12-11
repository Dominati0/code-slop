export function uniqueTags(posts) {
  return [...new Set(posts.flatMap((post) => post.tags))];
}
