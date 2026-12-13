import Stripe from "stripe";

function required(name) {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is not set`);
  return value;
}

const stripe = new Stripe(required("STRIPE_SECRET_KEY"));

export async function charge(customerId, amountCents) {
  return stripe.paymentIntents.create({
    customer: customerId,
    amount: amountCents,
    currency: "usd",
  });
}

export function jwtSecret() {
  return required("JWT_SECRET");
}
