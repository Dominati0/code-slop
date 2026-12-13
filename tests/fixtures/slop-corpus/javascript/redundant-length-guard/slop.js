export function renderTags(tags, container) {
  if (tags.length > 0) {
    tags.forEach((tag) => {
      const el = document.createElement("span");
      el.textContent = tag;
      container.appendChild(el);
    });
  }
}

export function totalPrice(cart) {
  let total = 0;
  if (cart.items.length !== 0) {
    for (const item of cart.items) {
      total += item.price * item.quantity;
    }
  }
  return total;
}
