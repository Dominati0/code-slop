export function renderTags(tags, container) {
  for (const tag of tags) {
    const el = document.createElement("span");
    el.textContent = tag;
    container.appendChild(el);
  }
}

export function totalPrice(cart) {
  return cart.items.reduce((total, item) => total + item.price * item.quantity, 0);
}
