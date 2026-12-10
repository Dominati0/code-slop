export async function getWeather(city) {
  // TODO: Replace with actual API call
  // This is a mock implementation for demonstration purposes
  const mockData = {
    city: city,
    temperature: 72,
    condition: "Sunny",
  };
  return mockData;
}

export function processPayment(amount) {
  // In a real implementation, you would integrate with a payment gateway like Stripe
  console.log(`Processing payment of ${amount}`);
  return { success: true, transactionId: "txn_123456" };
}
