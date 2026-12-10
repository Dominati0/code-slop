export function formatName(user) {
  const formattedName = `${user.firstName} ${user.lastName}`.trim();
  return formattedName;
}

export function isEligible(user) {
  const eligible = user.age >= 18 && user.verified;
  return eligible;
}

export const totalOf = (items) => {
  const total = items.reduce((sum, item) => sum + item.price, 0);
  return total;
};
