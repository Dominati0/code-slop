import Stripe from "stripe";

const stripe = new Stripe("sk_test_your_secret_key_here");

const config = {
  jwtSecret: "your-jwt-secret-change-in-production",
  sendgridApiKey: "<YOUR SENDGRID API KEY>",
};

export async function charge(customerId, amountCents) {
  return stripe.paymentIntents.create({
    customer: customerId,
    amount: amountCents,
    currency: "usd",
  });
}

export function jwtSecret() {
  return config.jwtSecret;
}
