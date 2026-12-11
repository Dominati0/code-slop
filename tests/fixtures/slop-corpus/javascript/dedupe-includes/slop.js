export function uniqueTags(posts) {
  const tags = [];
  for (const post of posts) {
    for (const tag of post.tags) {
      if (!tags.includes(tag)) {
        tags.push(tag);
      }
    }
  }
  return tags;
}
