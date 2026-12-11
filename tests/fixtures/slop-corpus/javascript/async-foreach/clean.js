export async function saveAll(db, records) {
  await Promise.all(records.map((record) => db.insert(record)));
}

export async function loadConfig(fs, path) {
  return JSON.parse(await fs.readFile(path, "utf8"));
}
