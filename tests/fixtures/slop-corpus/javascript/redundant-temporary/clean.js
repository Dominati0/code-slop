export function formatName(user) {
  return `${user.firstName} ${user.lastName}`.trim();
}

export function isEligible(user) {
  return user.age >= 18 && user.verified;
}

export const totalOf = (items) => items.reduce((sum, item) => sum + item.price, 0);
