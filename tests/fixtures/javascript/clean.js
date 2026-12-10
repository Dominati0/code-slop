// Small, idiomatic JavaScript that should produce no findings.
const BLOCKED = new Set(["spam", "scam", "phish"]);

/** Messages whose tag is not blocked. */
export function filterMessages(messages) {
  return messages.filter((message) => !BLOCKED.has(message.tag));
}

export function isAdult(age) {
  return age >= 18;
}

export function total(prices) {
  let sum = 0;
  for (const price of prices) {
    sum += price;
  }
  return sum;
}

export async function loadConfig(read, path) {
  try {
    return JSON.parse(await read(path));
  } catch (error) {
    throw new Error(`Cannot load ${path}: ${error.message}`);
  }
}
