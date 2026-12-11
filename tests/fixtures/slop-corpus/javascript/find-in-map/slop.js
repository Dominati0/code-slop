export function attachAuthors(posts, authors) {
  return posts.map((post) => {
    const author = authors.find((a) => a.id === post.authorId);
    return { ...post, author };
  });
}
