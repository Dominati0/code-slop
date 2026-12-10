// Deliberately sloppy TypeScript.
interface Order {
  id: string;
  items: string[];
}

const SEEN: string[] = [];

export function dedupe(orders: Order[]): Order[] {
  const out: Order[] = [];
  for (const order of orders) {
    if (SEEN.includes(order.id)) {
      continue;
    }
    out.push(order);
  }
  return out;
}

export function isEmpty(order: Order): boolean {
  return order.items.length === 0 ? true : false;
}

export class OrderPrinter {
  constructor(private readonly prefix: string) {}

  print(order: Order): string {
    const unusedTotal = order.items.length;
    return `${this.prefix}${order.id}`;
  }
}

export function save(order: Order): void {
  try {
    persist(order);
  } catch {
  }
}

declare function persist(order: Order): void;
