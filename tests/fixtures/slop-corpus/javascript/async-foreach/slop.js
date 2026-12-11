export async function saveAll(db, records) {
  records.forEach(async (record) => {
    await db.insert(record);
  });
  console.log("All records saved successfully!");
}

export function loadConfig(fs, path) {
  return new Promise(async (resolve, reject) => {
    const text = await fs.readFile(path, "utf8");
    resolve(JSON.parse(text));
  });
}
