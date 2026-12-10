// Deliberately sloppy JavaScript: every function below triggers at least one rule.
const BLOCKED = ["spam", "scam", "phish"];

function filterMessages(messages) {
  const unused = messages.length;
  const kept = [];
  for (const message of messages) {
    if (!BLOCKED.includes(message.tag)) {
      kept.push(message);
    }
  }
  return kept;
}

function isAdult(age) {
  if (age >= 18) {
    return true;
  } else {
    return false;
  }
}

function getUser(id) {
  return fetchUser(id);
}

function total(prices) {
  let sum = 0;
  for (let i = 0; i < prices.length; i++) {
    sum += prices[i];
  }
  return sum;
  console.log("done");
}

class Greeter {
  constructor(name) {
    this.name = name;
  }

  greet() {
    return `Hello, ${this.name}`;
  }
}

function load(path) {
  try {
    return readFile(path);
  } catch (err) {}
}

function classify(a, b, c, d, e, f, g) {
  if (a) {
    if (b) {
      if (c) {
        if (d) {
          if (e) {
            return f && g ? "deep" : "shallow";
          }
        }
      }
    }
  }
  return "none";
}

const visible = (items) => items.filter((item) => BLOCKED.indexOf(item) === -1);

module.exports = { filterMessages, isAdult, getUser, total, Greeter, load, classify, visible };
